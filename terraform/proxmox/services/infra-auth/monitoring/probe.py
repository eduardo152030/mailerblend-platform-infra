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


def private_probe_address(container):
    attachments = container["NetworkSettings"]["Networks"]
    bindings = container["HostConfig"]["PortBindings"]
    if os.environ.get("INFRA_AUTH_PROBE_PROFILE") == "cutover":
        labels = container["Config"]["Labels"]
        if (labels.get("com.docker.compose.project"), labels.get("com.docker.compose.service")) != ("infra-auth", "auth"):
            raise ValueError("Unexpected cutover probe service")
        if set(attachments) != {"infra-auth_default", "infra-auth_cutover_smtp"}:
            raise ValueError("Unexpected cutover probe networks")
        if bindings != {"9999/tcp": [{"HostIp": "192.168.1.75", "HostPort": "18090"}]}:
            raise ValueError("Unexpected published GoTrue endpoint")
        subprocess.run(["nft", "list", "chain", "inet", "infra_auth_cutover", "ingress"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
        name = "infra-auth_default"
    else:
        ((name, _),) = attachments.items()
        if bindings:
            raise ValueError("Unexpected published GoTrue endpoint")
    network, = json.loads(docker("network", "inspect", name))
    address = ipaddress.IPv4Address(attachments[name]["IPAddress"])
    if not network["Internal"] or not address.is_private or address.is_loopback:
        raise ValueError("Expected private internal GoTrue")
    return address



def login(credentials):
    if set(credentials) != {"email", "password"} or not credentials["email"].endswith("@example.test"):
        raise ValueError("Synthetic account required")
    cid = docker("compose", "ps", "-q", "auth").decode().strip()
    container, = json.loads(docker("inspect", cid))
    address = private_probe_address(container)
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
    path = Path(os.environ.get("INFRA_AUTH_PROBE_SECRETS_DIR", os.environ["INFRA_AUTH_SECRETS_DIR"])) / "synthetic_probe.json"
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
