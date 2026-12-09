#!/usr/bin/env python3
"""Render isolated QA scrape/alerts from the actual production candidates."""
from pathlib import Path
import os
import yaml

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(os.getenv("GENERATED_DIR", "/generated"))
OUT.mkdir(mode=0o700, exist_ok=True)
CONFIG = Path(os.getenv("PROM_CONFIG_ROOT", str(ROOT / "services/infra-prom/config")))
scrape = yaml.safe_load((CONFIG / "scrapes/agent-notifications.yml").read_text())
valid = scrape[0]
valid.update({
    "job_name": "eva-agent-notifications", "scheme": "http",
    "static_configs": [{"targets": ["agent-api:8000"], "labels": {"project": "agent-notifications-qa"}}],
    "scrape_interval": "5s", "scrape_timeout": "3s",
    "authorization": {"type": "Bearer", "credentials_file": "/generated/monitoring-token"},
})
invalid = dict(valid)
invalid.update({
    "job_name": "eva-agent-notifications-invalid",
    "authorization": {"type": "Bearer", "credentials_file": "/generated/invalid-token"},
})
config = {
    "global": {"scrape_interval": "5s", "evaluation_interval": "5s"},
    "rule_files": ["/generated/alerts.yml"],
    "scrape_configs": [valid, invalid],
}
(OUT / "prometheus.yml").write_text(yaml.safe_dump(config, sort_keys=False))
rules = yaml.safe_load((CONFIG / "rules/agent-notifications.yml").read_text())
for group in rules["groups"]:
    for rule in group["rules"]:
        if "for" in rule:
            rule["for"] = "5s"
(OUT / "alerts.yml").write_text(yaml.safe_dump(rules, sort_keys=False))
for name, value in (
    ("monitoring-token", os.environ["AGENT_NOTIFICATIONS_MONITORING_TOKEN"]),
    ("invalid-token", "invalid-synthetic-monitoring-token"),
):
    path = OUT / name
    path.write_text(value)
    os.chown(path, 65534, 65534)
    path.chmod(0o600)
print("QA Prometheus config and private credential files rendered")
