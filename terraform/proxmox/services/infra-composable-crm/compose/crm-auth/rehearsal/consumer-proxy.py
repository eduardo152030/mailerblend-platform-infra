"""Exercise the existing CRM ingress routes on loopback in CT639."""
import argparse
import fcntl
import importlib.util
import ipaddress
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from html import unescape
from urllib.error import URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import build_opener, HTTPSHandler, ProxyHandler

from recovery import admin_token, CaptureRedirect, send


def load(directory, name):
    spec = importlib.util.spec_from_file_location(name, directory / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def address(container):
    raw = subprocess.check_output([
        "docker", "inspect", "--format",
        '{{with index .NetworkSettings.Networks "infra-auth_default"}}{{.IPAddress}}{{end}}',
        container,
    ], text=True).strip()
    host = ipaddress.IPv4Address(raw)
    if not host.is_private or host.is_loopback:
        raise ValueError("Expected private Compose address")
    return host


def exercise(request, auth, mail, key):
    direct = build_opener(ProxyHandler({}), CaptureRedirect()).open
    email = f"compat187-proxy.{secrets.token_hex(8)}@example.test"
    old, new = (secrets.token_urlsafe(32) for _ in range(2))
    users = auth + "/admin/users"
    created, account, _ = send(users, "POST", {
        "email": email, "password": old, "email_confirm": True,
    }, admin_token(key), opener=direct)
    assert created in (200, 201), created
    try:
        def login(password):
            return request("/token?grant_type=password", "POST", {"email": email, "password": password})

        status, session, _ = login(old)
        assert status == 200 and session["user"]["id"] == account["id"]
        assert request("/user", token=session["access_token"])[1]["id"] == account["id"]
        assert request("/logout", "POST", {}, session["access_token"])[0] == 204
        assert request("/token?grant_type=refresh_token", "POST",
                       {"refresh_token": session["refresh_token"]})[0] in (400, 401, 403)

        query = urlencode({"redirect_to": "http://auth:9999/restablecer"})
        assert request("/recover?" + query, "POST", {"email": email})[0] == 200
        for _ in range(12):
            _, inbox, _ = send(mail + "/messages", opener=direct)
            message = next((entry for entry in inbox["messages"]
                            if any(addr["Address"] == email for addr in entry["To"])), None)
            if message:
                break
            time.sleep(1)
        else:
            raise AssertionError("Synthetic recovery mail did not arrive")

        status, body, _ = send(mail + "/message/" + message["ID"], opener=direct)
        assert status == 200
        link = urlsplit(unescape(re.search(r'href="(https?://[^"]+)"', body["HTML"])[1]))
        assert link.path == "/auth/v1/verify"
        status, _, headers = request("/verify?" + link.query)
        redirect = urlsplit(headers["Location"])
        assert status in (302, 303) and redirect.netloc == "auth:9999" and redirect.path == "/restablecer"
        assert request("/user", "PUT", {"password": new},
                       parse_qs(redirect.fragment)["access_token"][0])[0] == 200
        assert login(old)[0] == 400
        assert login(new)[1]["user"]["id"] == account["id"]
        for path in ("/token", "/logout", "/recover"):
            assert request(path)[0] == 403
        assert request("/verify", "POST", {})[0] == 403
        for path in ("/health", "/.well-known/openid-configuration", "/.well-known/jwks.json"):
            assert request(path)[0] == 404
        print("PASS: verified TLS, five candidate Nginx routes, methods, recovery and UUID continuity", flush=True)
    finally:
        status, _, _ = send(users + "/" + account["id"], "DELETE",
                            token=admin_token(key), opener=direct)
        assert status in (200, 204), status


def wait_ready(port):
    for _ in range(20):
        with socket.socket() as ready:
            if ready.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.1)
    raise RuntimeError("Loopback Nginx failed to start")


def probe(request):
    try:
        return int(request("/user")[0] == 401)
    except URLError:
        return 0


def publish_probe(path, value):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(f'ct639_compat_proxy_probe_success{{integration_test_run="ct639-consumer-187"}} {value}\n')
    temporary.chmod(0o644)
    temporary.replace(path)


def stop_proxy(process):
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=10)


def exercise_probe(command, nginx, port, request):
    path = Path("/var/lib/node_exporter/textfile/ct639-consumer-187.prom")
    if path.exists():
        raise RuntimeError("A previous CT639 probe is still active")
    try:
        healthy = probe(request)
        assert healthy == 1
        publish_probe(path, healthy)
        print("PASS: real loopback probe healthy", flush=True)
        time.sleep(45)
        stop_proxy(nginx)
        failed = probe(request)
        assert failed == 0
        publish_probe(path, failed)
        print("PASS: real loopback probe detected stopped test proxy", flush=True)
        time.sleep(110)

        restored = subprocess.Popen(command, start_new_session=True)
        try:
            wait_ready(port)
            healthy = probe(request)
            assert healthy == 1
            publish_probe(path, healthy)
            print("PASS: real loopback probe recovered after test proxy restart", flush=True)
            time.sleep(110)
        finally:
            stop_proxy(restored)
    finally:
        path.unlink(missing_ok=True)


def main():
    if socket.gethostname() != "infra-auth":
        raise ValueError("Run inside the verified CT639 guest")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--probe-window", action="store_true")
    args = parser.parse_args()
    with Path("/run/lock/infra-auth-proxy-187.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args)


def run(args):
    binary, source = args.binary.resolve(), args.source.resolve()
    auth = f"http://{address('infra-auth-auth-1')}:9999"
    mail = f"http://{address('infra-auth-mailpit-1')}:8025/api/v1"
    key = sys.stdin.buffer.read().strip()
    original = load(source, "activate-gotrue")
    recovery = load(source, "enable-password-recovery")
    routes = recovery.update(original.LOCATIONS)
    assert routes.count("http://192.168.1.118:18090") == 5
    routes = routes.replace("http://192.168.1.118:18090", auth)

    with tempfile.TemporaryDirectory(prefix="crm-proxy-187-") as directory:
        root = Path(directory)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
                        "-keyout", "test.key", "-out", "test.crt"],
                       cwd=root, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        config = root / "nginx.conf"
        config.write_text(f"""pid {root}/nginx.pid;
error_log {root}/error.log crit;
events {{}}
http {{
  access_log off;
  client_body_temp_path {root}/client;
  proxy_temp_path {root}/proxy;
  fastcgi_temp_path {root}/fastcgi;
  uwsgi_temp_path {root}/uwsgi;
  scgi_temp_path {root}/scgi;
  limit_req_zone $binary_remote_addr zone=crm_auth_login:1m rate=5r/s;
  server {{
    listen 127.0.0.1:{port} ssl;
    ssl_certificate {root}/test.crt;
    ssl_certificate_key {root}/test.key;
{routes}
  }}
}}
""")
        command = [str(binary), "-p", directory, "-c", str(config)]
        subprocess.run(command + ["-t"], check=True, capture_output=True)
        foreground = command + ["-g", "daemon off;"]
        nginx = subprocess.Popen(foreground, start_new_session=True)
        try:
            proxy = f"https://127.0.0.1:{port}/auth/v1"
            tls = ssl.create_default_context(cafile=str(root / "test.crt"))
            opener = build_opener(ProxyHandler({}), HTTPSHandler(context=tls), CaptureRedirect()).open

            def request(path, *args, **kwargs):
                return send(proxy + path, *args, opener=opener, **kwargs)

            wait_ready(port)
            exercise(request, auth, mail, key)
            if args.probe_window:
                exercise_probe(foreground, nginx, port, request)
        finally:
            stop_proxy(nginx)


def interrupted(_signum, _frame):
    for signum in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(signum, signal.SIG_IGN)
    raise InterruptedError("Proxy rehearsal interrupted")


if __name__ == "__main__":
    for signum in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(signum, interrupted)
    try:
        main()
    except Exception as error:
        print("Proxy test stopped:", type(error).__name__)
        raise SystemExit(1) from None
