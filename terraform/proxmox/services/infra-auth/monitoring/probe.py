"""Report a synthetic login from the CT host without emitting session data."""
import ipaddress
import json
import os
from pathlib import Path
import stat
import subprocess
import time
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def docker(*args):
    return subprocess.check_output(["docker", *args], stderr=subprocess.DEVNULL, timeout=4)


def login(credentials):
    if set(credentials) != {"email", "password"} or not credentials["email"].endswith("@example.test"):
        raise ValueError("Synthetic account required")
    cid = docker("compose", "ps", "-q", "auth").decode().strip()
    container, = json.loads(docker("inspect", cid))
    ((name, attachment),) = container["NetworkSettings"]["Networks"].items()
    network, = json.loads(docker("network", "inspect", name))
    address = ipaddress.IPv4Address(attachment["IPAddress"])
    if not network["Internal"] or not address.is_private or container["HostConfig"]["PortBindings"]:
        raise ValueError("Expected private internal GoTrue")
    base = f"http://{address}:9999"
    request = Request(base + "/token?grant_type=password",
                      json.dumps(credentials).encode(), {"Content-Type": "application/json"})
    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(request, timeout=4) as response:
        token = json.load(response).get("access_token")
        if response.status != 200 or not token:
            return False
    logout = Request(base + "/logout", b"{}", {"Content-Type": "application/json",
                                               "Authorization": "Bearer " + token})
    with opener.open(logout, timeout=4) as response:
        return response.status == 204


def main():
    path = Path(os.environ["INFRA_AUTH_SECRETS_DIR"]) / "synthetic_probe.json"
    if not path.exists():
        print("infra_auth_synthetic_login_enabled 0")
        return
    print("infra_auth_synthetic_login_enabled 1")
    started = time.monotonic()
    try:
        info = path.lstat()
        if info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o400 or not stat.S_ISREG(info.st_mode):
            raise ValueError("Insecure probe file")
        success = login(json.loads(path.read_text()))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        success = False
    print(f"infra_auth_synthetic_login_success {int(success)}")
    print(f"infra_auth_synthetic_login_duration_seconds {time.monotonic() - started:.3f}")


if __name__ == "__main__":
    main()
