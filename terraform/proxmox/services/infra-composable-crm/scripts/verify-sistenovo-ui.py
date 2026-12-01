"""Verify the exact UI artifacts and cache semantics over direct and public HTTP."""
import hashlib
from html.parser import HTMLParser
import json
import re
import sys
from urllib.parse import urljoin
from urllib.request import HTTPRedirectHandler, build_opener


ROUTES = ("/", "/dashboard", "/como-funciona", "/contactos", "/oportunidades",
          "/presupuestos", "/formulario_web")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Scripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = []

    def handle_starttag(self, tag, attrs):
        source = dict(attrs).get("src")
        if tag == "script" and source:
            self.files.append(source)


def fetch(url):
    with build_opener(NoRedirect()).open(url, timeout=10) as response:
        if response.status != 200:
            raise RuntimeError(f"Unexpected status for {url}")
        policy = {part.strip().lower() for field in response.headers.get_all("Cache-Control", [])
                  for part in field.split(",")}
        return response.read(), policy


def verify(revision, *origins):
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("Invalid expected revision")
    html_baseline = None
    bundle_baseline = None
    for origin in origins:
        version, policy = fetch(origin + "/version.json")
        if "no-store" not in policy or json.loads(version) != {"revision": revision}:
            raise RuntimeError(f"Unexpected revision or version cache policy at {origin}")
        for path in ROUTES:
            html, policy = fetch(origin + path)
            if "no-store" not in policy or b"<title>Sistenovo CRM</title>" not in html:
                raise RuntimeError(f"Unexpected HTML branding or cache policy at {origin}{path}")
            if html_baseline is None:
                html_baseline = html
            if html != html_baseline:
                raise RuntimeError(f"HTML differs at {origin}{path}")
        scripts = Scripts()
        scripts.feed(html_baseline.decode())
        if not scripts.files or any(not re.fullmatch(r"/assets/[^/]+-[A-Za-z0-9_-]{8}\.js", script)
                                    for script in scripts.files):
            raise RuntimeError(f"Unexpected script paths at {origin}")
        bundles = {}
        for script in scripts.files:
            content, policy = fetch(urljoin(origin, script))
            if not {"public", "immutable", "max-age=31536000"} <= policy:
                raise RuntimeError(f"Unexpected script cache policy at {origin}{script}")
            bundles[script] = hashlib.sha256(content).hexdigest()
        if bundle_baseline is None:
            bundle_baseline = bundles
        if bundles != bundle_baseline:
            raise RuntimeError(f"Bundle bytes differ at {origin}")
        _, policy = fetch(origin + "/robots.txt")
        if "no-cache" not in policy:
            raise RuntimeError(f"Unexpected static asset cache policy at {origin}")
    return {"revision": revision, "routes": len(ROUTES), "html_sha256": hashlib.sha256(html_baseline).hexdigest(),
            "bundles": bundle_baseline}


if __name__ == "__main__":
    print(json.dumps(verify(*sys.argv[1:])))
