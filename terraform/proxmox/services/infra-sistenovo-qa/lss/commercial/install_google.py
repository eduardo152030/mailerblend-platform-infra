"""Stage Compose env files privately; only QA material may leave WSL."""
import argparse
import os
from pathlib import Path
import re
import stat
import subprocess


def private(path, data):
    if not path.exists():
        with path.open('xb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    s = path.lstat()
    if (not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != os.getuid()
            or stat.S_IMODE(s.st_mode) != 0o600 or path.read_bytes() != data):
        raise SystemExit("Private file mismatch. No overwrite.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("known_hosts", type=Path)
    parser.add_argument("--remove-confirmed-source", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    source = Path("/tmp/googlecredentials.txt")
    st = source.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1 or stat.S_IMODE(st.st_mode) != 0o600:
        raise SystemExit("Unsafe source")
    raw = source.read_bytes()
    keys = {}
    for line in raw.decode().splitlines():
        labels = re.findall(r'lss-(?:prod|qa)-(?:places|pagespeed)', line)
        values = re.findall(r'(?<![\w-])AIza[\w-]{35}(?![\w-])', line)
        if labels or values:
            if len(labels) != 1 or len(values) != 1 or labels[0] in keys:
                raise SystemExit("Ambiguous input")
            keys[labels[0]] = values[0]
    if len(set(keys.values())) != 4:
        raise SystemExit("Expected four distinct values")
    dest = Path.home()/".config"/"infra-excraper"
    dest.mkdir(mode=0o700, exist_ok=True)
    if dest.is_symlink() or dest.stat().st_uid != os.getuid() or stat.S_IMODE(dest.stat().st_mode) != 0o700:
        raise SystemExit("Unsafe private directory")
    for env in ["prod", "qa"]:
        data = ("GOOGLE_PLACES_KEY=" + keys[f'lss-{env}-places'] + "\nPAGESPEED_KEY=" +
                keys[f'lss-{env}-pagespeed'] + "\n").encode()
        private(dest/f"{env}.env", data)
    check = subprocess.check_output(["ssh-keygen","-lf",str(args.known_hosts)])
    if b"SHA256:aXMgKGX4utwjlRTH0M9BanTyj50Ohwi9n8TNsIsKw5Y " not in check:
        raise SystemExit("Unexpected QA host")
    remote = """import os,sys,socket,stat
from pathlib import Path
if socket.gethostname()!='infra-sistenovo-qa':sys.exit(1)
os.umask(0o077)
""" + __import__('inspect').getsource(private) + """
private(Path('/opt/lss-qa/google.env'),sys.stdin.buffer.read())"""
    import shlex
    subprocess.run(["ssh","-o","StrictHostKeyChecking=yes","-o","BatchMode=yes","-o",
                    "UserKnownHostsFile="+str(args.known_hosts),"infra-sistenovo-qa",
                    "python3 -c "+shlex.quote(remote)],input=data,check=True)
    print("Verified private env files WSL QA + PROD and CT637 QA only")
    if args.remove_confirmed_source and source.lstat()==st and source.read_bytes()==raw:
        source.unlink()
        print("Source removed")


if __name__ == "__main__":
    main()
