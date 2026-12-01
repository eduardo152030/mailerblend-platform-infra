"""Render a targeted cache-policy fragment for the CRM vhost on CT109."""
import re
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


if __name__ == "__main__":
    if sys.argv[1:] == ["map"]:
        sys.stdout.write(MAP)
    elif sys.argv[1:] == ["vhost"]:
        sys.stdout.write(render(sys.stdin.read()))
    else:
        raise SystemExit("usage: private-cache-policy.py map|vhost")
