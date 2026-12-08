#!/usr/bin/env python3
"""Isolated Prometheus scrape/alert acceptance, using only synthetic fixtures."""
import argparse
import json
import os
import time
import urllib.parse
from uuid import uuid4

import e2e

PROM = "http://prometheus:9090"
CASE = None


def query(expression):
    url = PROM + "/api/v1/query?" + urllib.parse.urlencode({"query": expression})
    code, raw, _ = e2e.http_text(url)
    body = json.loads(raw)
    assert code == 200 and body["status"] == "success", body
    return body["data"]["result"]


def alerts():
    code, raw, _ = e2e.http_text(PROM + "/api/v1/alerts")
    body = json.loads(raw)
    assert code == 200 and body["status"] == "success", body
    return {item["labels"]["alertname"]: item["state"] for item in body["data"]["alerts"]}


def expect(alert, firing=True, timeout=75):
    deadline = time.monotonic() + timeout
    seen = {}
    while time.monotonic() < deadline:
        seen = alerts()
        if (seen.get(alert) == "firing") == firing and (firing or seen.get(alert) != "firing"):
            evidence = {"case": CASE, "alert": alert, "state": seen.get(alert), "result": "PASS"}
            write(evidence)
            print(json.dumps(evidence))
            return
        time.sleep(1)
    raise AssertionError(f"alert {alert} did not reach {'firing' if firing else 'recovery'}: {seen}")


def write(detail):
    path = e2e.pathlib.Path(f"/results/monitoring-{CASE}.json")
    path.write_text(json.dumps(detail, indent=2), encoding="utf-8")


def baseline():
    deadline = time.monotonic() + 75
    values, invalid = [], []
    while time.monotonic() < deadline:
        values = query('up{job="eva-agent-notifications"}')
        invalid = query('up{job="eva-agent-notifications-invalid"}')
        if values and values[0]["value"][1] == "1" and invalid and invalid[0]["value"][1] == "0":
            break
        time.sleep(1)
    assert values and values[0]["value"][1] == "1", values
    assert invalid and invalid[0]["value"][1] == "0", invalid
    expect("EvaAgentNotificationsScrapeDown", False)
    code, _, _ = e2e.http_text(e2e.DIRECT + "/metrics", {"Authorization": "Bearer invalid-synthetic-monitoring-token"})
    assert code == 401, code
    write({"case": "baseline_scrape_and_invalid_auth", "target_up": 1, "invalid_target_up": 0, "invalid_http": code, "result": "PASS"})


def slow_document():
    e2e.control([{"delay": 20}], reset=True)
    body = e2e.payload(summary="Slow document with independent heartbeat")
    body["delivery_format"] = "DOCUMENT"
    body["report"] = {"name": "slow-report.md", "content": "synthetic slow document"}
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(lambda: (e2e.send(body), e2e.wait(body["notification_id"], timeout=35)))
        time.sleep(2)
        code, raw_health, _ = e2e.http_text(e2e.DIRECT + "/health", e2e.monitoring_headers())
        health = json.loads(raw_health)
        assert code == 200 and health["checks"]["worker_heartbeat"], health
        future.result()
    write({"case": "slow_document_heartbeat", "healthy_during_20s_delivery": True, "result": "PASS"})


def insert_terminal(status, count=1):
    for _ in range(count):
        body = e2e.payload(summary=f"Monitoring {status} fixture")
        body["occurrence_id"] = str(uuid4())
        with e2e.db_connect() as conn:
            conn.execute("""
                INSERT INTO agent_notifications.requests(
                    notification_id,agent_name,idempotency_key,request_hash,project_name,task_id,
                    event_type,status,payload,next_attempt_at
                ) VALUES (%s,'codex',%s,'0','agent-notifications-qa','qa-monitoring','TASK_PROGRESS',%s,%s::jsonb,now()+interval '1 hour')
            """, (body["notification_id"], body["idempotency_key"], status, json.dumps(body)))


def delete_terminal(status):
    with e2e.db_connect() as conn:
        conn.execute("DELETE FROM agent_notifications.requests WHERE status=%s", (status,))


def main():
    global CASE
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=["baseline", "worker-down", "worker-recovered", "api-down", "api-recovered", "db-down", "db-recovered", "backlog", "backlog-recovered", "failed", "failed-recovered", "unknown", "unknown-recovered", "slow-document"])
    CASE = parser.parse_args().case
    if CASE == "baseline": return baseline()
    if CASE == "slow-document": return slow_document()
    if CASE == "backlog":
        insert_terminal("QUEUED", 110)
        return expect("EvaAgentNotificationsQueueBacklog")
    if CASE == "backlog-recovered":
        delete_terminal("QUEUED")
        return expect("EvaAgentNotificationsQueueBacklog", False)
    if CASE in {"failed", "unknown"}:
        insert_terminal("FAILED" if CASE == "failed" else "DELIVERY_UNKNOWN")
        return expect("EvaAgentNotificationsFailed" if CASE == "failed" else "EvaAgentNotificationsDeliveryUnknown")
    if CASE in {"failed-recovered", "unknown-recovered"}:
        delete_terminal("FAILED" if CASE == "failed-recovered" else "DELIVERY_UNKNOWN")
        return expect("EvaAgentNotificationsFailed" if CASE == "failed-recovered" else "EvaAgentNotificationsDeliveryUnknown", False)
    if CASE.endswith("recovered"):
        return expect("EvaAgentNotificationsScrapeDown" if CASE.startswith(("api", "db")) else "EvaAgentNotificationsNotReady", False)
    if CASE == "db-down":
        code, _, _ = e2e.http_text(e2e.DIRECT + "/health", e2e.monitoring_headers())
        assert code == 503, code
        return expect("EvaAgentNotificationsScrapeDown")
    return expect("EvaAgentNotificationsScrapeDown" if CASE.startswith("api") else "EvaAgentNotificationsNotReady")


if __name__ == "__main__":
    main()
