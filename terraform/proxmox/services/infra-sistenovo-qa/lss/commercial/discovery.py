"""CT637. Select public professional references for the three-slot pilot."""
import json
import re
import socket
import subprocess
import unicodedata

PACKS = ("GUARDIAN", "MOTOR", "FORTALEZA")
QUERY = """
SELECT DISTINCT ?person ?personLabel ?company ?companyLabel ?profile ?role ?industryLabel ?employees WHERE {
  ?company wdt:P159 wd:Q1492 ; wdt:P452 ?industry .
  VALUES ?role { wdt:P169 wdt:P112 }
  ?company ?role ?person .
  ?person wdt:P6634 ?profile ; wdt:P31 wd:Q5 .
  FILTER NOT EXISTS { ?person wdt:P570 ?death }
  FILTER NOT EXISTS { ?person wdt:P6634 ?other FILTER(?other != ?profile) }
  FILTER NOT EXISTS { ?company p:P169 ?stmt . ?stmt ps:P169 ?person ; pq:P582 ?end .
                      FILTER(?role = wdt:P169 && ?end <= NOW()) }
  OPTIONAL { ?company wdt:P1128 ?employees }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "es,en". }
} ORDER BY ?person ?company LIMIT 100
"""


def normalize(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))


def matches(pack, query, row):
    parts = normalize(query).split(" and ")
    if len(parts) != 3 or parts[-1] not in ("barcelona", "girona", "tarragona", "lleida"):
        return False
    roles, sectors = [group.replace('"', '').strip('()').split(' or ') for group in parts[:2]]
    role = normalize(row["title"]).replace("direccion de ", "director de ").replace("direccion general", "director general")
    sector = normalize(row["industry"])
    if not any(re.search(r'\b' + re.escape(r) + r'\b', role) for r in roles if r):
        return False
    size = row.get("size")
    low, high = {"GUARDIAN": (1, 10), "MOTOR": (8, 25), "FORTALEZA": (21, None)}[pack]
    if size is not None and (size < low or (high and size > high)):
        return False
    if "ecommerce" in sectors:
        sectors.append("comercio electronico")
    if "agencia" in sectors and sector in ("publicidad", "publicidad en internet"):
        sectors.append("publicidad")
    if "servicios" in sectors and sector == "consultoria estrategica":
        sectors.append("consultoria")
    return any(s and re.search(r'\b'+re.escape(s)+r'\b', sector) for s in sectors)


def public_rows(bindings):
    for binding in bindings:
        data = {k: v["value"] for k, v in binding.items()}
        person, company = (data[key].split("/")[-1] for key in ("person", "company"))
        if not all(re.fullmatch(r"Q[1-9][0-9]*", q) for q in (person, company)):
            continue
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{1,99}", data["profile"]):
            continue
        name, org = data["personLabel"], data["companyLabel"]
        if any(not x.isprintable() or not 1 < len(x) <= 100 or re.fullmatch(r"Q\d+", x)
               or set('{}<>').intersection(x) for x in (name, org)):
            continue
        yield dict(full_name=name, company=org, industry=data["industryLabel"],
                   size=int(data["employees"]) if data.get("employees", "").isdigit() else None,
                   title="CEO" if data["role"].endswith("P169") else "Fundador",
                   linkedin_url="https://www.linkedin.com/in/"+data["profile"].lower(),
                   source="WIKIDATA", person=person, organization=company)


def provider_status():
    return {
        "primary": "CRM_CONSENTED",
        "manual_import": "ENABLED",
        "wikidata": "DISABLED_BY_DEFAULT",
        "linkedin_browser_scraping": "DISABLED_ADR003",
        "enrichment_before_acceptance": "BLOCKED",
    }


def refresh(allow_wikidata=False):
    if not allow_wikidata:
        print(json.dumps(provider_status(), sort_keys=True))
        return
    import requests
    if socket.gethostname() != "infra-sistenovo-qa":
        raise SystemExit("CT637 only")
    command = ["docker", "exec", "-i", "lss-integrated-qa-crm-postgres-1", "psql",
               "-XqAt", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "lss_crm_qa"]
    rows = subprocess.check_output(command, input="""
        SELECT json_build_object('pack',pack,'query',query) FROM linkedin_queries_kb q
        WHERE is_active AND meta->>'source'='sistenovo-416'
        AND NOT EXISTS (SELECT FROM linkedin_import_batches WHERE idempotency_key='pilot416-'||q.pack)
        AND NOT EXISTS (SELECT FROM lss416_reference WHERE pack=q.pack AND expires_at>now() AND query=q.query)
        ORDER BY priority DESC,id""", text=True)
    queries = {}
    for line in rows.splitlines():
        obj = json.loads(line)
        if obj["pack"] in PACKS:
            queries.setdefault(obj["pack"], obj["query"])
    if not queries:
        print("No open slots requiring refresh")
        return
    response = requests.get("https://query.wikidata.org/sparql",
                            params={"query": QUERY, "format": "json"},
                            headers={"User-Agent": "Sistenovo-CRM/1.0 (https://www.sistenovo.es/)"},
                            timeout=35, allow_redirects=False)
    if response.status_code != 200:
        raise SystemExit(f"Wikidata HTTP {response.status_code}, no retry")
    candidates = sorted(public_rows(response.json()["results"]["bindings"]),
                        key=lambda r: (r['size'] is None, r['person']))
    chosen, used = [], set()
    for pack, query in queries.items():
        for row in candidates:
            if row["linkedin_url"] not in used and matches(pack, query, row):
                chosen.append(dict(pack=pack, query=query, data=row))
                used.add(row["linkedin_url"])
                break
    # Bind as data via stdin, never interpolate provider strings into SQL or argv.
    consumer = """import json,sys,asyncio
from app.db import get_pool
async def load():
 pool=await get_pool()
 async with pool.acquire() as db, db.transaction():
  assert await db.fetchval('SELECT current_database()')=='lss_crm_qa'
  for row in json.load(sys.stdin):
   await db.execute('''INSERT INTO lss416_reference(pack,query,data,expires_at)
      VALUES($1,$2,$3::text::jsonb,now()+interval '7 days')
      ON CONFLICT(pack) DO UPDATE SET query=excluded.query,data=excluded.data,expires_at=excluded.expires_at''',
      row['pack'],row['query'],json.dumps(row['data']))
asyncio.run(load())"""
    subprocess.run(["docker", "exec", "-i", "lss-integrated-qa-crm-api-1", "python", "-c", consumer],
                   input=json.dumps(chosen), text=True, check=True, stderr=subprocess.DEVNULL)
    print("Selected packs", [r["pack"] for r in chosen])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--status", action="store_true", help="Report provider policy without network calls")
    group.add_argument("--allow-wikidata", action="store_true", help="Explicit opt-in to secondary Wikidata catalog refresh")
    args = parser.parse_args()
    if args.allow_wikidata:
        refresh(allow_wikidata=True)
    else:
        refresh(allow_wikidata=False)
