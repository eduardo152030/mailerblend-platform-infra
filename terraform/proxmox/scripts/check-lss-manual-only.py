#!/usr/bin/env python3
"""Reject unattended/prohibited LinkedIn effects in versioned n8n JSON definitions.

Attended Chromium/Playwright outreach happens in the CRM workspace (ADR-003);
n8n workflows must never invoke login/search/invite/check or anti-detection.
"""
import argparse
import json
from pathlib import Path

PROHIBITED = (
    "/login",
    "/search/people",
    "/job/search",
    "/job/invite",
    "/job/check-connection",
    "linkedin.com/search/",
    "linkedin.com/messaging/",
    "disable-blink-features=automationcontrolled",
    "--disable-blink-features=automationcontrolled",
)


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from strings(key)
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def violations(payload):
    found = set()
    for value in strings(payload):
        lowered = value.lower().replace(" ", "")
        for pattern in PROHIBITED:
            if pattern in lowered:
                found.add(pattern)
    return sorted(found)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("workflows", nargs="+", type=Path)
    args = parser.parse_args()
    failed = False
    for path in args.workflows:
        payload = json.loads(path.read_text())
        found = violations(payload)
        if found:
            failed = True
            print(f"{path}: prohibited LinkedIn effects: {', '.join(found)}")
        else:
            print(f"{path}: attended-outreach n8n policy PASS")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
