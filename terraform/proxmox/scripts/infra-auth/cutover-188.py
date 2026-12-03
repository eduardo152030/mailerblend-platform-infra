#!/usr/bin/env python3
"""Stage an exact CT109 candidate or transfer auth state between stopped writers."""

import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import socket
import stat
import os
import subprocess
import tempfile


SOURCE = "192.168.1.118:18090"
ROUTES = ("token", "recover", "verify", "user", "logout")
GUESTS = {
    "source": (618, "infra-composable-crm", "crm-auth-auth-1", "supabase-db"),
    "destination": (639, "infra-auth", "infra-auth-auth-1", "infra-auth-postgres-1"),
}


def render(text, digest, upstream, freeze):
    if hashlib.sha256(text.encode()).hexdigest() != digest:
        raise ValueError("CT109 vhost changed since review")
    if text.count(f"http://{SOURCE}/") != len(ROUTES):
        raise ValueError("Unexpected number of legacy upstream references")
    if upstream != "192.168.1.75:18090" or not ipaddress.ip_address(upstream.split(":")[0]).is_private:
        raise ValueError("Unreviewed destination")
    for route in ROUTES:
        location = (rf"(?m)(^[ \t]*location = /auth/v1/{route} \{{\n"
                    r"(?:(?!^[ \t]*(?:location\b|\}))[\s\S])*?)")
        proxy = rf"(^[ \t]*)proxy_pass http://{re.escape(SOURCE)}/{route};$"
        line = "return 503;" if freeze else f"proxy_pass http://{upstream}/{route};"
        text, count = re.subn(location + proxy, lambda m: m[1] + m[2] + line, text)
        if count != 1:
            raise ValueError(f"Unexpected vhost block for {route}")
    if f"http://{SOURCE}/" in text:
        raise ValueError("Legacy upstream remains present")
    return text


def run(argv, *, stdin=None, stdout=subprocess.PIPE):
    return subprocess.run(argv, stdin=stdin, stdout=stdout, stderr=subprocess.DEVNULL,
                          check=True, timeout=300).stdout


def guest_cmd(member, *argv):
    return ["pct", "exec", str(member[0]), "--", *argv]


def pg_cmd(member, command, *args):
    return guest_cmd(member, "docker", "exec", "-i", member[3], command, *args)


def scalar(member, sql):
    return run(pg_cmd(member, "psql", "-XAt", "-U", "postgres", "-d", "postgres",
                      "-v", "ON_ERROR_STOP=1", "-c", sql)).decode().strip()


def require_frozen(member):
    if run(guest_cmd(member, "hostname")).decode().strip() != member[1]:
        raise RuntimeError("Unexpected guest")
    status = run(guest_cmd(member, "docker", "inspect", "-f",
                           "{{.State.Status}} {{.HostConfig.RestartPolicy.Name}}", member[2])).decode().strip()
    if status != "exited no":
        raise RuntimeError("GoTrue must be stopped with automatic restart disabled")
    if scalar(member, "SELECT NOT rolcanlogin FROM pg_roles WHERE rolname='crm_auth'") != "t":
        raise RuntimeError("The auth SQL role must be NOLOGIN throughout transfer")
    if scalar(member, "SELECT count(*) FROM pg_stat_activity WHERE usename='crm_auth'") != "0":
        raise RuntimeError("GoTrue SQL connections are still present")


INTEGRITY_SQL = r"""
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL TIME ZONE 'UTC';
SET LOCAL search_path TO pg_catalog;
SELECT format($fmt$SELECT %L,count(*),encode(sha256(convert_to(COALESCE(string_agg(row_hash, '' ORDER BY row_hash), ''), 'UTF8')),'hex') FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex') AS row_hash FROM %I.%I t) r$fmt$,
              tablename, schemaname, tablename)
FROM pg_tables WHERE schemaname='auth' ORDER BY tablename
\gexec
SELECT format('SELECT %L,last_value,is_called FROM %I.%I', sequencename, schemaname, sequencename)
FROM pg_sequences WHERE schemaname='auth' ORDER BY sequencename
\gexec
SELECT rolname,rolsuper,rolinherit,rolcreaterole,rolcreatedb,rolcanlogin,rolreplication,rolbypassrls
FROM pg_roles WHERE rolname='crm_auth';
SELECT parent.rolname,child.rolname,a.admin_option,a.inherit_option,a.set_option
FROM pg_auth_members a JOIN pg_roles parent ON parent.oid=a.roleid JOIN pg_roles child ON child.oid=a.member
WHERE 'crm_auth' IN (parent.rolname,child.rolname) ORDER BY parent.rolname,child.rolname;
SELECT t.typname,e.enumsortorder,e.enumlabel
FROM pg_type t JOIN pg_enum e ON e.enumtypid=t.oid
WHERE t.typnamespace='auth'::regnamespace ORDER BY t.typname,e.enumsortorder;
SELECT sequencename,sequenceowner,data_type,start_value,min_value,max_value,increment_by,cycle,cache_size
FROM pg_sequences WHERE schemaname='auth' ORDER BY sequencename;
SELECT nspname,pg_get_userbyid(nspowner),nspacl
FROM pg_namespace WHERE nspname='auth';
SELECT relname,relkind,pg_get_userbyid(relowner),relacl,relrowsecurity,relforcerowsecurity
FROM pg_class WHERE relnamespace='auth'::regnamespace ORDER BY relname,relkind;
SELECT c.relname,a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attacl,
       pg_get_expr(d.adbin,d.adrelid)
FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
LEFT JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum
WHERE c.relnamespace='auth'::regnamespace AND a.attnum>0 AND NOT a.attisdropped
ORDER BY c.relname,a.attnum;
SELECT c.relname,k.conname,pg_get_constraintdef(k.oid)
FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid
WHERE c.relnamespace='auth'::regnamespace ORDER BY c.relname,k.conname;
SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname='auth' ORDER BY tablename,indexname;
SELECT tablename,policyname,permissive,roles,cmd,qual,with_check
FROM pg_policies WHERE schemaname='auth' ORDER BY tablename,policyname;
SELECT c.relname,t.tgname,t.tgenabled,pg_get_triggerdef(t.oid)
FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
WHERE c.relnamespace='auth'::regnamespace AND NOT t.tgisinternal ORDER BY c.relname,t.tgname;
SELECT p.oid::regprocedure,pg_get_userbyid(p.proowner),p.proacl,pg_get_functiondef(p.oid)
FROM pg_proc p WHERE p.pronamespace='auth'::regnamespace AND p.prokind IN ('f','p')
ORDER BY p.oid::regprocedure::text;
COMMIT;
"""


def integrity(member, directory):
    with tempfile.TemporaryFile(dir=directory) as statements:
        statements.write(INTEGRITY_SQL.encode())
        statements.seek(0)
        return run(pg_cmd(member, "psql", "-XAt", "-U", "postgres", "-d", "postgres",
                          "-v", "ON_ERROR_STOP=1"), stdin=statements)



def check_window(approval):
    now = datetime.now(timezone.utc)
    if not datetime.fromisoformat(approval["valid_from"]) <= now < datetime.fromisoformat(approval["valid_until"]):
        raise ValueError("Outside the authorized execution window")


def copy_frozen(src, dst, directory, verify_window):
    for member in (src, dst):
        require_frozen(member)
    expected = integrity(src, directory)
    # Native archive options from #186. The migration archive lives only in
    # a private temporary filesystem on the PVE node.
    with tempfile.TemporaryFile(dir=directory) as archive:
        run(pg_cmd(src, "pg_dump", "-U", "postgres", "-Fc", "-n", "auth",
                   "-d", "postgres"), stdout=archive)
        if archive.tell() == 0:
            raise RuntimeError("Archive is empty")
        archive.seek(0)
        for member in (src, dst):
            require_frozen(member)
        verify_window()
        run(pg_cmd(dst, "pg_restore", "-U", "postgres", "--exit-on-error",
                   "--clean", "--if-exists", "--single-transaction", "-d", "postgres"),
            stdin=archive)
    require_frozen(src)
    require_frozen(dst)
    if expected != integrity(src, directory) or expected != integrity(dst, directory):
        raise RuntimeError("Auth integrity comparison failed; keep both writers stopped")


def transfer(direction, authorization, directory):
    if socket.gethostname() != "pve":
        raise RuntimeError("Run on the verified PVE node")
    descriptor = os.open(authorization, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor) as manifest:
        details = os.fstat(manifest.fileno())
        if not stat.S_ISREG(details.st_mode) or details.st_uid != 0 or details.st_mode & 0o077:
            raise ValueError("Approval file must be a private regular file owned by root")
        approved = json.load(manifest)
    if approved.get("issue") != 188 or approved.get("direction") != direction:
        raise ValueError("Missing approval for this transfer direction")
    if approved.get("script_sha256") != hashlib.sha256(Path(__file__).read_bytes()).hexdigest():
        raise ValueError("Script does not match the authorized artifact")
    check_window(approved)
    if approved.get("freeze_verified") is not True or approved.get("recovery_verified") is not True:
        raise ValueError("Freeze and existing recovery means must be verified")
    directory = directory.resolve()
    if not directory.is_relative_to("/run") or not directory.is_dir() or directory.stat().st_mode & 0o077:
        raise ValueError("Transfer directory must be private")
    src, dst = (GUESTS[key] for key in ("source", "destination"))
    if direction == "rollback":
        src, dst = dst, src
    with Path("/run/lock/infra-auth-cutover-188.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        copy_frozen(src, dst, directory, lambda: check_window(approved))
    print("Auth transfer and integrity comparison complete; both writers remain stopped.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    proxy = commands.add_parser("render-proxy")
    proxy.add_argument("vhost", type=Path)
    proxy.add_argument("output", type=Path)
    proxy.add_argument("--sha256", required=True)
    proxy.add_argument("--freeze", action="store_true")
    copy = commands.add_parser("transfer")
    copy.add_argument("direction", choices=("forward", "rollback"))
    copy.add_argument("--authorization", type=Path, required=True)
    copy.add_argument("--private-directory", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "render-proxy":
        text = args.vhost.read_bytes().decode()
        result = render(text, args.sha256, "192.168.1.75:18090", args.freeze)
        with args.output.open("x") as output:
            output.write(result)
    else:
        transfer(args.direction, args.authorization, args.private_directory)


if __name__ == "__main__":
    main()
