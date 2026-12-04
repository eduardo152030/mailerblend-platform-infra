#!/usr/bin/env python3
"""Scoped LSS Compose lifecycle; never targets stable QA or global Docker state."""
import argparse
import fcntl
import json
import os
import stat
import subprocess
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRIVATE_HTTPS_STATE = Path("/opt/lss-qa/private-https/enabled")
INFERENCE_STATE = Path("/opt/lss-qa/inference/enabled")
PROTECTED_PROJECTS = {"sistenovo-crm-qa", "lxc-monitoring"}
PROTECTED_VOLUMES = {"sistenovo-crm-qa_qa_postgres"}
CONTRACTS = {
    "lss-integrated-qa": {
        "file": "compose.yml",
        "services": ("crm-postgres", "n8n-postgres", "auth", "crm-api", "crm-ui", "n8n",
                     "signals-worker", "redis", "mailpit", "mock-providers", "result-init",
                     "result-exporter", "router", "e2e-runner"),
        "networks": ("lss-integrated-backend", "lss-integrated-edge"),
        "volumes": ("lss_crm_postgres", "lss_n8n_postgres", "lss_n8n_home", "lss_qa_results"),
    },
    "lss-migration-rehearsal": {
        "file": "compose.rehearsal.yml", "services": ("postgres",),
        "networks": ("lss-migration-rehearsal_rehearsal",), "volumes": ("lss_rehearsal_pg",),
    },
}


def parser():
    value = argparse.ArgumentParser(description=__doc__)
    value.add_argument("action", choices=("describe", "up", "stop", "down", "ps"))
    value.add_argument("--project", required=True)
    value.add_argument("--compose-file", required=True)
    value.add_argument("--project-dir", required=True)
    value.add_argument("--env-file", required=True)
    value.add_argument("--profile", choices=("e2e",))
    value.add_argument("--delete-data", action="store_true")
    value.add_argument("--approve-disposable-data")
    value.add_argument("--dry-run", action="store_true")
    return value


def validate(args):
    if args.project in PROTECTED_PROJECTS or args.project not in CONTRACTS:
        raise ValueError("protected or unknown Compose project")
    contract = CONTRACTS[args.project]
    project_dir = Path(args.project_dir).resolve()
    compose_file = Path(args.compose_file).resolve()
    expected_file = (ROOT / contract["file"]).resolve()
    if project_dir != ROOT or compose_file != expected_file:
        raise ValueError("project directory and Compose file must match the versioned LSS contract")
    supplied_env = Path(args.env_file)
    env_file = supplied_env.resolve()
    if supplied_env.is_symlink() or not env_file.is_file():
        raise ValueError("environment file must be a non-symlink regular file")
    if stat.S_IMODE(env_file.stat().st_mode) & 0o077:
        raise ValueError("environment file must not be accessible to group or other users")
    text = compose_file.read_text()
    if f"name: {args.project}" not in text or any(name in text for name in PROTECTED_VOLUMES):
        raise ValueError("Compose identity or protected-volume guard failed")
    if args.profile and args.project != "lss-integrated-qa":
        raise ValueError("E2E profile belongs only to the integrated project")
    if args.action != "up" and args.profile:
        raise ValueError("profile selection is accepted only for up")
    if args.delete_data and (args.project != "lss-migration-rehearsal" or args.action != "down" or
                             args.approve_disposable_data != "lss-migration-rehearsal:lss_rehearsal_pg"):
        raise ValueError("data deletion requires rehearsal down and its exact disposable-volume acknowledgment")
    if args.approve_disposable_data and not args.delete_data:
        raise ValueError("data acknowledgment requires --delete-data")
    return contract, compose_file, env_file


@contextmanager
def exclusive_heavy_workload(enabled):
    if not enabled:
        yield
        return
    with Path("/tmp/lss-qa-heavy.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("another E2E or migration rehearsal is active") from exc
        yield


def private_https_enabled(args):
    return args.project == "lss-integrated-qa" and PRIVATE_HTTPS_STATE.is_file()


def inference_enabled(args):
    return args.project == "lss-integrated-qa" and INFERENCE_STATE.is_file()


def command(args, contract, compose_file, env_file, *, https_enabled=None, ai_enabled=None):
    result = ["docker", "compose", "--project-name", args.project,
              "--project-directory", str(ROOT), "--env-file", str(env_file),
              "--file", str(compose_file)]
    if https_enabled is None:
        https_enabled = private_https_enabled(args)
    if https_enabled:
        result += ["--file", str(ROOT / "private-https/compose.yml")]
    if ai_enabled is None:
        ai_enabled = inference_enabled(args)
    if ai_enabled:
        if not https_enabled:
            raise ValueError("the inference overlay requires the active private HTTPS overlay")
        result += ["--file", str(ROOT / "inference/transport/compose.yml")]
    if args.profile:
        result += ["--profile", args.profile]
    if args.action == "up":
        result += ["up", "--no-build", "--detach"]
    elif args.action == "down":
        result += ["down"]
        if args.delete_data:
            result += ["--volumes"]
    elif args.action == "stop":
        result += ["stop"]
    else:
        result += ["ps", "--all"]
    return result


def main(argv=None):
    args = parser().parse_args(argv)
    contract, compose_file, env_file = validate(args)
    descriptor = {"project": args.project, "compose_file": str(compose_file),
                  "project_dir": str(ROOT), "env_file": str(env_file), **contract}
    print(json.dumps({"operation": args.action, "contract": descriptor}, sort_keys=True))
    if args.action == "describe" or args.dry_run:
        if args.dry_run and args.action != "describe":
            print(json.dumps({"command": command(args, contract, compose_file, env_file)}))
        return 0
    heavy = args.project == "lss-migration-rehearsal" and args.action == "up" or bool(args.profile)
    integrated_up = args.project == "lss-integrated-qa" and args.action == "up"
    with exclusive_heavy_workload(heavy or integrated_up):
        https_enabled = private_https_enabled(args)
        ai_enabled = inference_enabled(args)
        if integrated_up and ai_enabled and not Path("/opt/lss-qa/inference/socket/llama.sock").is_socket():
            raise ValueError("start the private inference socket before recreating the router")
        if integrated_up and https_enabled:
            rules = subprocess.run(
                ["nft", "list", "chain", "inet", "lss_qa_isolation", "forward"],
                capture_output=True, text=True, timeout=10,
            )
            if rules.returncode or 'comment "lss-private-https-ct109"' not in rules.stdout:
                raise ValueError("private HTTPS ingress is missing; restore it before starting LSS")
        compose = command(args, contract, compose_file, env_file, https_enabled=https_enabled,
                          ai_enabled=ai_enabled)
        return subprocess.run(compose, timeout=300).returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        raise SystemExit(f"LSS lifecycle refused: {error}") from None
