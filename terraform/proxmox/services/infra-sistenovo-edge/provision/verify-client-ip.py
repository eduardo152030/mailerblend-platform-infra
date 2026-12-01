#!/usr/bin/env python3
"""Read one synthetic probe from tcpdump; report only observed address headers."""
import ipaddress
import re
import sys

probe = re.compile(rb"GET /__sgtm_ip_probe_" + sys.argv[1].encode("ascii") + rb" HTTP/1\.1")
ct109 = ipaddress.ip_address("192.168.1.71")
matched = False
headers = {}
for raw in sys.stdin.buffer:
    if probe.search(raw):
        matched = True
        headers.clear()
    elif matched:
        line = raw.strip()
        key, separator, value = line.partition(b":")
        if separator and key.lower() in (b"x-real-ip", b"x-forwarded-for"):
            headers[key.lower()] = value.strip().decode("ascii")
        if len(headers) == 2:
            real_ip = ipaddress.ip_address(headers[b"x-real-ip"])
            last_forwarded = ipaddress.ip_address(headers[b"x-forwarded-for"].split(",")[-1].strip())
            if real_ip != last_forwarded or real_ip == ct109 or not real_ip.is_global:
                sys.exit("FAIL: las cabeceras no reflejan el peer público")
            print(f"PASS: X-Real-IP = último X-Forwarded-For = {real_ip}")
            sys.exit(0)
sys.exit("FAIL: no se observó la petición sintética completa")
