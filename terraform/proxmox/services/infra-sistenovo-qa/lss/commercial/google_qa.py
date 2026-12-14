"""One QA discovery budget for #416. Keep only Place IDs and independent Lighthouse measurements."""
import json
import os
from pathlib import Path
import re
import socket
import sys
from urllib.parse import urlsplit

import requests

TERMS = {"GUARDIAN": "clínica dental", "FORTALEZA": "empresa logística", "MOTOR": "agencia marketing digital"}
ROOT = Path("/opt/lss-qa")
LEDGER = ROOT / "backups" / "google-416-new"
PLACES = "https://places.googleapis.com/v1/places:searchText"
PSI = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"


def call(pack, operation, key, **params):
    path = LEDGER / f"{pack}-{operation}.json"
    with path.open("x") as f:
        json.dump({"state": "reserved"}, f)
        f.flush()
        os.fsync(f.fileno())
    result = {"state": "unconfirmed"}
    try:
        headers = {"X-Goog-Api-Key": key}
        if operation == "places":
            headers["X-Goog-FieldMask"] = "places.id,places.websiteUri,places.businessStatus"
            response = requests.post(PLACES, headers=headers, json=params, timeout=20, allow_redirects=False)
        else:
            response = requests.get(PSI, headers=headers, params=params, timeout=100, allow_redirects=False)
        result["http"] = response.status_code
        body = response.json()
        if response.status_code != 200 or "error" in body:
            result["state"] = "denied" if response.status_code in (401,403) else "failed"
            for detail in body.get("error", {}).get("details", []):
                reason = detail.get("reason", "")
                if re.fullmatch("[A-Z_]{1,60}", reason):
                    result["reason"] = reason
            raise SystemExit("Provider rejected request. Budget consumed.")
        result["state"] = "ok"
        return body
    except (ValueError, requests.RequestException):
        raise SystemExit("Provider failure. Do not retry.") from None
    finally:
        path.write_text(json.dumps(result))
        print(pack, operation, result, flush=True)


def website(row):
    url = row.get("websiteUri", "")
    u = urlsplit(url)
    if (row.get("businessStatus") == "OPERATIONAL" and re.fullmatch(r"[A-Za-z0-9_-]+", row.get("id",""))
            and u.scheme == "https" and not u.username and not u.password and not u.port
            and re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", u.hostname or "")
            and not any(u.hostname == d or u.hostname.endswith("." + d)
                        for d in ("linkedin.com", "instagram.com", "facebook.com", "google.com", "tiktok.com", "x.com"))):
        return "https://" + u.hostname + "/"


def main():
    # Historical single-use pilot. This ledger is closed; normal execution is read-only.
    if socket.gethostname() != "infra-sistenovo-qa":
        raise SystemExit("CT637 only")
    os.umask(0o077)
    if sys.argv[1:] != ["--execute-authorized-pilot"] or any(LEDGER.glob("*-places.json")):
        print("Pilot closed or not requested. No external traffic.")
        return
    LEDGER.mkdir(mode=0o700, exist_ok=True)
    env = ROOT / "google.env"
    if env.stat().st_mode & 0o077 or env.is_symlink():
        raise SystemExit("Unsafe env")
    keys = dict(line.split("=", 1) for line in env.read_text().splitlines())
    if keys["GOOGLE_PLACES_KEY"] == keys["PAGESPEED_KEY"]:
        raise SystemExit("Independent credentials required")
    if any(json.loads(p.read_text()).get("state") != "ok" and json.loads(p.read_text()).get("http") != 400
           for p in LEDGER.glob("*-*.json")):
        raise SystemExit("Budget halted")
    for pack, term in TERMS.items():
        if (LEDGER / f"{pack}-places.json").exists():
            print(pack, "already accounted")
            continue
        data = call(pack, "places", keys["GOOGLE_PLACES_KEY"], textQuery=term+" Barcelona",
                    regionCode="ES", languageCode="es", pageSize=5,
                    locationRestriction={"rectangle":{"low":{"latitude":41.28,"longitude":2.04},
                                                      "high":{"latitude":41.51,"longitude":2.28}}})
        for row in data.get("places", []):
            url = website(row)
            if not url:
                continue
            record = {"pack": pack, "place_id": row["id"]}
            output = LEDGER / f"{pack}.json"
            output.write_text(json.dumps(record))
            response = call(pack, "psi", keys["PAGESPEED_KEY"], url=url, strategy="mobile", category="performance")
            report = response.get("lighthouseResult", {})
            score = report.get("categories", {}).get("performance", {}).get("score")
            if type(score) in (float,int) and 0 <= score <= 1 and not report.get("runtimeError"):
                record.update(performance=round(score*100), measured_at=report.get("fetchTime"))
                output.write_text(json.dumps(record))
                print(pack, "mobile performance", record["performance"], flush=True)
            break
        else:
            print(pack, "no eligible website", flush=True)


if __name__ == "__main__":
    main()
