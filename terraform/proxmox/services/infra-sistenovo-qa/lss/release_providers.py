"""Update the two LSS providers on CT637 using the installed, pinned dependencies."""
import argparse
import fcntl
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile

ROOT = Path("/opt/lss-qa")
SOURCE = ROOT / "source/terraform/proxmox/services/infra-sistenovo-qa/lss"
ENV = ROOT / "lss-integrated.env"
BASES = {
    "mock-providers": ("LSS_MOCK_IMAGE", "mock_provider.py",
                       "1e96759e3341e909e61b4a8082687f2ad17e08d65be851f17daf3a511b8124fb"),
    "signals-worker": ("LSS_SIGNALS_WORKER_IMAGE", "signals_worker.py",
                       "8366c9884a3d957036d909cb2b96659fab082122223887601e9ebf41ef04f6f2"),
}


def docker(*args, **kwargs):
    result = subprocess.run(["docker", *args], capture_output=True, text=True, **kwargs)
    if result.returncode:
        raise SystemExit("Docker failed: " + args[0])
    return result.stdout.strip()


def install(text):
    with tempfile.NamedTemporaryFile(mode="w", dir=ROOT, delete=False) as stage:
        stage.write(text)
    os.replace(stage.name, ENV)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    args = parser.parse_args()
    if socket.gethostname() != "infra-sistenovo-qa" or not re.fullmatch("[0-9a-f]{40}", args.revision):
        raise SystemExit("Invalid QA target or revision")
    os.chdir(Path(__file__).resolve().parent)
    with (Path("/tmp/lss-qa-heavy.lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        before = ENV.read_text()
        after = before
        for service, (key, filename, digest) in BASES.items():
            tag = "lss-416-" + service + ":" + args.revision
            base = "lss-416-" + service + ":base-" + digest[:12]
            if docker("image", "inspect", "--format", "{{.Id}}", digest) != "sha256:" + digest:
                raise SystemExit("Missing rollback image")
            docker("tag", digest, base)
            if not docker("image", "ls", "-q", tag):
                recipe = (f"FROM {base}\nLABEL org.opencontainers.image.revision={args.revision}\n"
                          f"COPY {filename} /app/{filename}\n")
                docker("build", "--network=none", "--pull=false", "-t", tag, "-f", "-", ".", input=recipe)
            image = docker("image", "inspect", "--format", "{{.Id}}", tag)
            print(service, image)
            after, count = re.subn(rf"^{key}=sha256:(?:{digest}|{image[7:]})$", key + "=" + image,
                                   after, flags=re.MULTILINE)
            if count != 1:
                raise SystemExit("Unexpected image binding for " + key)
        compose = ["compose", "--project-name", "lss-integrated-qa", "--env-file", str(ENV),
                   "-f", str(SOURCE / "compose.yml"), "-f", str(SOURCE / "private-https/compose.yml")]
        if (ROOT / "inference/enabled").exists():
            compose += ["-f", str(SOURCE / "inference/transport/compose.yml")]
        up = [*compose, "up", "-d", "--no-deps", "--no-build", "--pull", "never",
              "--wait", "--wait-timeout", "90", *BASES]
        if before == after:
            docker(*up)
            print("UNCHANGED")
            return
        with tempfile.NamedTemporaryFile(mode="w", dir=ROOT / "backups",
                                         prefix="lss-provider-", delete=False) as backup:
            backup.write(before)
        print("BACKUP", backup.name)
        try:
            install(after)
            docker(*up)
        except BaseException:
            install(before)
            docker(*up)
            raise
        print("APPLIED")


if __name__ == "__main__":
    main()
