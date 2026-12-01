"""Render a targeted cache-policy fragment for the CRM vhost on CT109."""
from pathlib import Path
import re
import socket
import subprocess
import time
import sys


MAP = """map $uri $sistenovo_private_cache_control {
    default "";
    ~^/(?:_svc|auth)(?:/|$) "private, no-store";
}
"""
VHOST = "  server_name infra-svc01.mailerblend.com;\n"
HEADER = "  add_header Cache-Control $sistenovo_private_cache_control always;\n"


def render(config):
    if config.count(VHOST) != 2 or "listen 443 ssl" not in config:
        raise ValueError("Unexpected CRM vhost layout")
    if HEADER in config:
        return config
    locations = re.findall(r"(?m)^[ \t]+location [^\n]+\{\n[\s\S]*?^[ \t]+}", config)
    targeted = 0
    for block in locations:
        first_line = block.splitlines()[0]
        if not re.search(r"location (?:[=^~ ]+ )?/(?:_svc|auth)/", first_line):
            continue
        if "add_header " in block or "proxy_cache " in block or "proxy_hide_header Cache-Control" in block:
            raise ValueError("Review private location header and cache handling before applying")
        if "proxy_pass " in block:
            config = config.replace(first_line + "\n", first_line + "\n    proxy_cache off;\n    proxy_hide_header Cache-Control;\n", 1)
        targeted += 1
    if targeted < 3:
        raise ValueError("Expected private API and authentication locations")
    return config.replace(VHOST, VHOST + HEADER, 1)


def install():
    if socket.gethostname() != "edge-router":
        raise RuntimeError("Unexpected deployment host")
    vhost = Path("/etc/nginx/sites-available/infra-svc01.mailerblend.com.conf")
    mapping = Path("/etc/nginx/conf.d/sistenovo-private-cache.conf")
    original = vhost.read_text()
    candidate = render(original)
    if candidate == original and mapping.read_text() == MAP:
        return
    if mapping.exists():
        raise RuntimeError("Unexpected existing private-cache map")
    backup = vhost.with_name(vhost.name + time.strftime(".before-cache-%Y%m%dT%H%M%SZ", time.gmtime()))
    with backup.open("x") as handle:
        handle.write(original)
    try:
        mapping.write_text(MAP)
        vhost.write_text(candidate)
        subprocess.run(["nginx", "-t"], check=True)
        subprocess.run(["nginx", "-s", "reload"], check=True)
    except BaseException:
        vhost.write_text(original)
        mapping.unlink(missing_ok=True)
        subprocess.run(["nginx", "-t"], check=True)
        subprocess.run(["nginx", "-s", "reload"], check=True)
        raise
    print(f"CRM private cache protection active; rollback file {backup}")


if __name__ == "__main__":
    if sys.argv[1:] == ["map"]:
        sys.stdout.write(MAP)
    elif sys.argv[1:] == ["vhost"]:
        sys.stdout.write(render(sys.stdin.read()))
    elif sys.argv[1:] == ["apply"]:
        install()
    else:
        raise SystemExit("usage: private-cache-policy.py map|vhost|apply")
