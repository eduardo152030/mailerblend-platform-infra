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
    edge = networks.get("candidate-edge", {})
    require(edge.get("driver_opts", {}).get("com.docker.network.bridge.name") == "snvqa-edge"
            and not edge.get("enable_ipv6") and not edge.get("external"), "dedicated IPv4 edge bridge")
    require(all(net.get("internal") and not net.get("external")
                for name, net in networks.items() if name != "candidate-edge"), "internal service networks")
    services = spec["services"]
    if "worker" in services:
        require("qa-mailpit-verified" in services["worker"].get("profiles", []), "worker opt-in")
        worker = services["worker"]["environment"]
        require(worker.get("CRM_SMTP_HOST") == "mailpit" and worker.get("CRM_SMTP_PORT") == "1025"
                and worker.get("CRM_SMTP_TLS") == "none", "SMTP destination")
        require(worker.get("CRM_FORM_NOTIFICATIONS_WORKER_ENABLED") == "1"
                and not (worker.get("CRM_SMTP_USER") or worker.get("CRM_SMTP_PASSWORD")), "QA worker delivery policy")
    for service, config in services.items():
        require(config.get("network_mode") is None, "no network mode override")
        attached = set(config.get("networks", {}))
        require(("candidate-edge" in attached) == (service == "tls-upstream"), "edge attached to TLS only")
        if service == "tls-upstream":
            require(config.get("dns") == ["127.0.0.1"], "edge DNS forward target")
            require(len(config.get("ports", [])) == 1, "single edge port")
        for port in config.get("ports", []):
            host = port.get("host_ip")
            if service == "tls-upstream":
                require(host == "192.168.1.74" and str(port.get("published")) == "18443", "private TLS binding")
            else:
                require(False, "only TLS publishes a port")
    require(services["lead-gateway"]["environment"].get("CRM_API_BASE") == "http://api:8080", "private authority destination")
    api = services["api"]["environment"]
    require(api.get("CRM_FORM_NOTIFICATIONS_ENABLED") == "1" and
            api.get("CRM_FORM_NOTIFICATION_RECIPIENTS") == "notifications-qa@example.test", "synthetic QA delivery")
    require(api.get("CRM_ATTRIBUTION_SCOPE") == "sistenovo-qa" and
            api.get("QA_WEB_ORIGIN") == "https://qa-web.mailerblend.com", "exact QA scope and origin")
    for service in ("api", "ui"):
        require(services[service].get("pull_policy") == "never", "no implicit pull")
        require(re.fullmatch(r"sha256:[0-9a-f]{64}", services[service].get("image", "")), "immutable image ID")
    print("CT637 candidate: project, port bindings, internal networks, worker opt-in and local destinations verified")


if __name__ == "__main__":
    validate(json.load(sys.stdin))
