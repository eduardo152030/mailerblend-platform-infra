"""Check rendered candidate Compose JSON on stdin without echoing values."""
import json
import re
import sys


def require(condition, label):
    if not condition:
        raise SystemExit(f"Candidate rejected: {label}")


def validate(spec):
    require(spec["name"] == "sistenovo-crm-qa", "project name")
    networks = spec["networks"]
    require(all(net.get("internal") and not net.get("external") for net in networks.values()), "internal networks")
    services = spec["services"]
    if "worker" in services:
        require("qa-mailpit-verified" in services["worker"].get("profiles", []), "worker opt-in")
        require(services["worker"]["environment"].get("CRM_SMTP_HOST") == "mailpit", "SMTP destination")
    for service, config in services.items():
        require(config.get("network_mode") is None, "no network mode override")
        for port in config.get("ports", []):
            host = port.get("host_ip")
            if service == "tls-upstream":
                require(host == "192.168.1.74" and str(port.get("published")) == "18443", "private TLS binding")
            else:
                require(service in ("preview", "proxy") and host == "127.0.0.1", "loopback-only publication")
    require(services["lead-gateway"]["environment"].get("CRM_API_BASE") == "http://api:8080", "private authority destination")
    api = services["api"]["environment"]
    require(api.get("CRM_ATTRIBUTION_SCOPE") == "sistenovo-qa" and
            api.get("QA_WEB_ORIGIN") == "https://qa-web.mailerblend.com", "exact QA scope and origin")
    for service in ("api", "ui"):
        require(services[service].get("pull_policy") == "never", "no implicit pull")
        require(re.fullmatch(r"sha256:[0-9a-f]{64}", services[service].get("image", "")), "immutable image ID")
    print("CT637 candidate: project, port bindings, internal networks, worker opt-in and local destinations verified")


if __name__ == "__main__":
    validate(json.load(sys.stdin))
