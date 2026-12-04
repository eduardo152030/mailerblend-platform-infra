#!/usr/bin/env python3
"""Verify public QA CRM routes through CT109 with normal TLS verification."""
import json
import ssl
from urllib.error import HTTPError
from urllib.request import urlopen

BASE = "https://qa-lss.mailerblend.com"
CASES = {
    "/api/ready": 200,
    "/_svc/ready": 200,
    "/auth/v1/health": 200,
    "/api/v1/linkedin-sourcing/leads": 401,
    "/_svc/v1/linkedin-sourcing/leads": 401,
}


def main():
    context = ssl.create_default_context()
    statuses = {}
    for path, expected in CASES.items():
        try:
            with urlopen(BASE + path, timeout=20, context=context) as response:
                status = response.status
                response.read(128)
        except HTTPError as error:
            status = error.code
            error.read(128)
        statuses[path] = status
        if status != expected:
            raise AssertionError(f"Unexpected route status for {path}: {status} != {expected}")
    print(json.dumps({"contract": "lss-public-https-routes-v1", "statuses": statuses,
                      "tls_verified": True, "secrets_included": False}, sort_keys=True))


if __name__ == "__main__":
    main()
