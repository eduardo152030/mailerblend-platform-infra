#!/usr/bin/env python3
"""Owner-authorized real Telegram TEST notifications after hermetic QA PASS."""
import json
import os
import pathlib
import time
from uuid import uuid4

import e2e

RESULTS = []


def deliver(event, summary, report=None, full_result=None, pr=None):
    body = e2e.payload(event, summary="[TEST] " + summary)
    body["title"] = "[TEST] EVA agent notification · " + event
    body["environment"] = "CT637 isolated QA"
    if report:
        body["report"] = report
    if full_result:
        body["full_result"] = full_result
        body["delivery_format"] = "TEXT"
    if pr:
        body["pull_request_url"] = pr
    code, response = e2e.send(body, via_n8n=True)
    assert code in {200, 202} and response.get("ok"), f"real TEST enqueue failed {code}"
    delivered = e2e.wait(body["notification_id"], timeout=45)
    assert delivered["telegram_message_ids"], "real Telegram message_id missing"
    result = {
        "notification_id": body["notification_id"], "event": event,
        "status": delivered["status"], "message_ids": delivered["telegram_message_ids"],
        "document_message_id": delivered["document_message_id"],
    }
    RESULTS.append(result)
    print(json.dumps(result))


def main():
    deliver("TASK_COMPLETED", "Real Telegram delivery confirmation; synthetic QA 11/11 PASS.")
    deliver("TASK_FAILED", "Synthetic failed-task rendering; no real failure occurred.")
    deliver("TASK_BLOCKED", "Synthetic blocked-task rendering; no intervention required.")
    deliver("PR_CREATED", "Pull request link delivery.", pr="https://github.com/eduardo152030/mailerblend-platform-infra/pull/315")
    report = {"name": "eva-agent-notifications-TEST.md", "content": "# [TEST] Full report\n\nHermetic CT637 acceptance: 11/11 PASS.\n\nThis document verifies complete Markdown delivery.\n\nEND-TEST-MARKER\n"}
    deliver("TASK_COMPLETED", "Complete Markdown report attached.", report=report)
    long_result = "\n\n".join("[TEST] Long-message section %02d %s" % (i, "x" * 450) for i in range(24))
    deliver("TEST_COMPLETED", "Long-message fragmentation.", full_result=long_result)
    evidence = {"issue": 314, "mode": "real-owner-authorized-TEST", "passed": len(RESULTS), "failed": 0, "deliveries": RESULTS}
    path = pathlib.Path("/results/real-evidence.json")
    path.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps({"passed": len(RESULTS), "failed": 0, "evidence": str(path)}))


if __name__ == "__main__":
    main()
