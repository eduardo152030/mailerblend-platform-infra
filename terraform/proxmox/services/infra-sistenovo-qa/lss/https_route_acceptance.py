#!/usr/bin/env python3
"""Verify public QA CRM routes through CT109 with normal TLS verification."""
import json
import ssl
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "https://qa-lss.mailerblend.com"
CASES = {
    "/_svc/ready": 200,
    "/auth/v1/health": 404,  # Deliberately denied by the private HTTPS allowlist.
    "/auth/v1/token?grant_type=password": 400,
    "/_svc/v1/linkedin-sourcing/leads": 401,
}


def main():
    context = ssl.create_default_context()
    statuses = {}
    content_types = {}
    for path, expected in CASES.items():
        request = Request(BASE + path, data=b"{}" if path.startswith("/auth/v1/token") else None,
                          headers={"Content-Type": "application/json"},
                          method="POST" if path.startswith("/auth/v1/token") else "GET")
        try:
            with urlopen(request, timeout=20, context=context) as response:
                status = response.status
                content_type = response.headers.get_content_type()
                response.read(128)
        except HTTPError as error:
            status = error.code
            content_type = error.headers.get_content_type()
            error.read(128)
        statuses[path] = status
        content_types[path] = content_type
        if status != expected:
            raise AssertionError(f"Unexpected route status for {path}: {status} != {expected}")
        if path.startswith("/_svc/") and content_type != "application/json":
            raise AssertionError(f"UI fallback detected instead of JSON API for {path}")
    print(json.dumps({"contract": "lss-public-https-routes-v1", "statuses": statuses,
                      "content_types": content_types, "tls_verified": True,
                      "secrets_included": False}, sort_keys=True))


if __name__ == "__main__":
    main()
