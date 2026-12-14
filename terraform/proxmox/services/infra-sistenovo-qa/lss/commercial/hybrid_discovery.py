"""Hybrid discovery for QA: Google Places -> corporate web -> Brave public /in/ lookup.

Runs on the CT637 host (--refresh) because Docker networks are egress-isolated.
No LinkedIn requests, no scraping of restricted pages, conservative daily caps.
"""
import datetime
import fcntl
import html
import json
import os
from pathlib import Path
import re
import socket
import subprocess
from zoneinfo import ZoneInfo
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

BRAVE_URL = "https://api.search.brave.com/res/v1/web/search"
PLACES_URL = "https://places.googleapis.com/v1/places:searchText"
LEDGER_ROOT = Path("/opt/lss-qa/backups/hybrid-discovery")
CACHE_DIR = Path("/opt/lss-qa/commercial/discovery-cache")
MAX_BRAVE_PER_DAY = 12
MAX_PLACES_PER_DAY = 3
PLACE_TERMS = {
    "GUARDIAN": "despacho abogados",
    "MOTOR": "agencia marketing digital",
    "FORTALEZA": "empresa logística",
}
ROLES = ("CEO", "fundador", "fundadora", "socio fundador", "socia fundadora",
         "socio", "socia", "gerente", "director general", "director", "directora")
SECTORS = {
    "GUARDIAN": ("despacho", "abogados", "clínica", "clinica", "consultoría", "asesoría"),
    "MOTOR": ("agencia", "marketing", "publicidad", "servicios", "software"),
    "FORTALEZA": ("logística", "logistica", "industria", "industrial", "ecommerce"),
}
LINKEDIN_RE = re.compile(r"^/in/([a-zA-Z0-9._%~-]{2,100})/?$")
MADRID = ZoneInfo("Europe/Madrid")


def _parse_linkedin(url: str) -> str | None:
    try:
        parts = urlsplit((url or "").split("?")[0])
    except ValueError:
        return None
    if parts.scheme != "https" or not parts.hostname or not (parts.hostname == "linkedin.com" or parts.hostname.endswith(".linkedin.com")):
        return None
    m = LINKEDIN_RE.match(parts.path)
    return m.group(1).lower() if m else None


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = build_opener(_NoRedirect)


def _http_json(url: str, headers: dict, body: dict | None = None, params: dict | None = None) -> dict | None:
    if params:
        url += "?" + urlencode(params)
    req = Request(url, method="POST" if body is not None else "GET",
                  headers=headers, data=json.dumps(body).encode() if body is not None else None)
    try:
        with _OPENER.open(req, timeout=15) as resp:
            return json.loads(resp.read()) if resp.status == 200 else None
    except (HTTPError, URLError, ValueError, TimeoutError):
        return None


def _reserve(provider: str, key: str) -> bool:
    folder = LEDGER_ROOT / datetime.datetime.now(MADRID).date().isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    cap = MAX_BRAVE_PER_DAY if provider == "brave" else MAX_PLACES_PER_DAY
    with (folder / ".lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if len(list(folder.glob(f"{provider}-*.json"))) >= cap:
            return False
        try:
            with (folder / f"{provider}-{key}.json").open("x", encoding="utf-8") as handle:
                json.dump({"state": "reserved"}, handle)
            return True
        except FileExistsError:
            return False


def _cached(provider: str, key: str):
    path = LEDGER_ROOT / datetime.datetime.now(MADRID).date().isoformat() / f"{provider}-{key}.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("state") == "ok":
            return data["payload"]
    return None


def _finish(provider: str, key: str, payload) -> None:
    path = LEDGER_ROOT / datetime.datetime.now(MADRID).date().isoformat() / f"{provider}-{key}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"state": "ok", "payload": payload}, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def brave_search(query: str, api_key: str, count: int = 5) -> tuple[list[dict], bool]:
    import hashlib
    query = query.strip()[:200]
    if not query:
        return [], False
    safe = re.sub(r'[^a-zA-Z0-9áéíóúñüç .,()":-]', "_", query)[:70] + "-" + hashlib.sha256(query.encode()).hexdigest()[:10]
    cached = _cached("brave", safe)
    if cached is not None:
        return cached, False
    if not _reserve("brave", safe):
        return [], False
    data = _http_json(BRAVE_URL, {"X-Subscription-Token": api_key, "Accept": "application/json"},
                      params={"q": query, "count": count, "country": "es", "search_lang": "es"})
    rows = (data or {}).get("web", {}).get("results", [])[:count]
    if data is not None:
        _finish("brave", safe, rows)
    return rows, True


def places_search(pack: str, api_key: str) -> tuple[list[dict], bool]:
    cached = _cached("places", pack)
    if cached is not None:
        return cached, False
    if not _reserve("places", pack):
        return [], False
    data = _http_json(PLACES_URL, {
        "X-Goog-Api-Key": api_key, "Content-Type": "application/json",
        "X-Goog-FieldMask": "places.id,places.displayName,places.websiteUri,places.businessStatus,places.formattedAddress",
    }, body={"textQuery": PLACE_TERMS[pack] + " Barcelona", "pageSize": 5, "languageCode": "es", "regionCode": "ES"})
    places = (data or {}).get("places", [])[:5]
    if data is not None:
        _finish("places", pack, places)
    return places, True


def _norm(text: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", (text or "").casefold()) if not unicodedata.combining(c))


def _clean_person(text: str) -> str | None:
    text = html.unescape(re.sub(r"\s+", " ", text or "")).strip(" -|·•:,.\n")
    text = re.sub(r"^(?:el sr\.|la sra\.|sr\.|sra\.|don|doña)\s+", "", text, flags=re.I)
    if not (6 <= len(text) <= 70) or not (2 <= len(text.split()) <= 4):
        return None
    if not all(re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ'-]+", w) for w in text.split()):
        return None
    if _norm(text.split()[0]) in {"equipo", "contacto", "inicio", "quienes", "nosotros", "about", "socio", "socia", "fundador", "director", "agencia"}:
        return None
    return text


def extract_leader(pack: str, company: str, text: str) -> tuple[str, str] | None:
    """Find a 'Name, Role' or 'Role: Name' pattern in a public corporate snippet/page."""
    clean = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    clean = re.sub(r"\s+", " ", clean)
    name_pat = r"([A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+(?: [A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+){1,3})"
    role_pat = r"(CEO|COO|fundador(?:a)?|socio(?:a)? fundador(?:a)?|socio|socia|gerente|director(?:a)?(?: general)?)"
    for pat in (name_pat + r",?\s+(?:es\s+)?" + role_pat, role_pat + r"(?:\s+de\s+la\s+empresa)?[:\s,]+" + name_pat):
        for match in re.finditer(pat, clean, re.I if "name_pat" not in pat else 0):
            a, b = match.group(1), match.group(2)
            if a.upper() in ("CEO", "COO") or _norm(a).startswith(("fundador", "socio", "gerente", "director")):
                name, role = _clean_person(b), a
            else:
                name, role = _clean_person(a), b
            if name:
                return name, "CEO" if role.upper() == "CEO" else role.capitalize()
    return None


def extract_candidates(pack: str, query: str, brave_rows: list[dict], company_domains: set[str] | None = None, require_location: bool = True) -> list[dict]:
    """Parse public LinkedIn /in/ results from Brave and match role/sector/location."""
    q_norm = _norm(query)
    roles = [r for r in ROLES + ("abogada", "logistics director", "director de logistica") if _norm(r) in q_norm] or list(ROLES) + ["abogada", "logistics director", "director de logistica"]
    sectors = [s for s in SECTORS[pack] if _norm(s) in q_norm] or list(SECTORS[pack])
    results = []
    for row in brave_rows:
        slug = _parse_linkedin(row.get("url", ""))
        if not slug:
            continue
        if slug.startswith(("lss-", "eo-barcelona", "founder-ceo", "siccomunicacio")):
            continue
        title = html.unescape(row.get("title", ""))
        desc = html.unescape(row.get("description", ""))
        parts = re.split(r"\s+-\s+", title.split("|")[0].strip())
        name = _clean_person(parts[0] if parts else "")
        if not name or _norm(name.split()[0]) in {"el", "la", "los", "las", "nuestro", "nuestra", "equipo", "abogada", "ceo", "founder"}:
            continue
        combined = _norm(title + " " + desc)
        role = next((r for r in roles if re.search(r"\b" + re.escape(_norm(r)) + r"\b", combined)), None)
        if not role:
            continue
        synonyms = {
            "GUARDIAN": [("abogados", ("abogados", "advocats", "legal", "abogada", "bufete")), ("despacho", ("despacho", "bufete")), ("clínica", ("clinica", "clínica"))],
            "MOTOR": [("agencia", ("agencia", "marketing", "comunicacio", "comunicación", "media", "digital")), ("servicios", ("servicios", "consulting", "consultoria"))],
            "FORTALEZA": [("logística", ("logistica", "logística", "logistics", "fulfillment")), ("industria", ("industria", "industrial"))],
        }
        sector = next((s for s in sectors if _norm(s) in combined), None) or next(
            (label for label, words in synonyms[pack] if any(_norm(w) in combined for w in words)), None)
        if not sector:
            continue
        if require_location and "barcelona" not in combined and "cataluna" not in combined and "catalunya" not in combined:
            continue
        company = ""
        if len(parts) >= 3:
            cand = parts[-1].strip()
            if not any(w in _norm(cand) for w in ("metropolitan", "spain", "españa", "catalonia", "profile")):
                company = cand
        if not company:
            m = re.search(r"(?:socia? fundador(?:a)?(?: de)?|ceo (?:de|at)|director(?:a)? de \w+ en) ([A-ZÁÉÍÓÚÑ][\w&.-]+(?: [A-ZÁÉÍÓÚÑ][\w&.-]+){0,2})", title + " " + desc)
            if m:
                company = m.group(1).strip(" -·")
        company = re.sub(r"\s*\|.*$", "", company or SECTORS[pack][0])[:90]
        results.append({
            "full_name": name, "title": role.capitalize(), "company": company,
            "industry": sector, "size": None,
            "linkedin_url": "https://www.linkedin.com/in/" + slug,
            "source": "BRAVE_SEARCH", "corporate_url": "", "query": query,
        })
    return results


def discover_pack(pack: str, query: str, brave_key: str, google_key: str | None) -> tuple[list[dict], dict]:
    metrics = {"brave_queries": 0, "places_calls": 0, "cache_hits": 0}
    queries = {
        "GUARDIAN": 'site:linkedin.com/in "socia fundadora" abogados Barcelona',
        "MOTOR": 'site:linkedin.com/in "fundador" "agencia de marketing" Barcelona',
        "FORTALEZA": 'site:linkedin.com/in "director" "logística" Barcelona',
    }
    rows, external = brave_search(queries[pack], brave_key, count=10)
    metrics["brave_queries" if external else "cache_hits"] += 1
    candidates = extract_candidates(pack, query, rows)
    if not candidates:
        # Sector/location match may lack the role in the LinkedIn snippet; verify identity + role on the web.
        relaxed = extract_candidates(pack, "", rows, require_location=False)
        for cand in relaxed[:2]:
            ver, ext = brave_search(f'"{cand["full_name"]}" "{cand["company"]}" Barcelona (CEO OR fundador OR gerente)', brave_key, count=3)
            metrics["brave_queries" if ext else "cache_hits"] += 1
            tokens = [t for t in _norm(cand["full_name"]).split() if len(t) > 2][:2]
            matched = [r for r in ver if all(t in _norm(r.get("title", "") + " " + r.get("description", "")) for t in tokens)]
            for r in matched:
                leader = extract_leader(pack, cand["company"], r.get("title", "") + " " + r.get("description", ""))
                if not leader:
                    continue
                verified = extract_candidates(pack, query, [dict(r, url=cand["linkedin_url"], title=leader[0] + " - " + leader[1] + " - " + cand["company"])])
                for item in verified:
                    item["corporate_url"] = r["url"]
                candidates.extend(verified)
    if candidates:
        return candidates[:3], metrics
    places, ext = places_search(pack, google_key) if google_key else ([], False)
    metrics["places_calls" if ext else "cache_hits"] += 1 if google_key else 0
    for place in places[:3]:
        cname = place.get("displayName", {}).get("text", "")
        site = urlsplit(place.get("websiteUri", ""))
        if not cname or not site.hostname or "facebook" in site.hostname:
            continue
        extra, ext = brave_search(f'site:linkedin.com/in "{cname.split("|")[0].strip()}" Barcelona', brave_key, count=3)
        metrics["brave_queries" if ext else "cache_hits"] += 1
        candidates.extend(extract_candidates(pack, query, extra))
        if candidates:
            break
    return candidates[:3], metrics


def _read_env(path: str) -> dict:
    file = Path(path)
    return dict(line.split("=", 1) for line in file.read_text().splitlines() if "=" in line and not line.startswith("#")) if file.exists() else {}


def refresh_host() -> None:
    if socket.gethostname() != "infra-sistenovo-qa":
        raise SystemExit("CT637 host only")
    brave_key = _read_env("/opt/lss-qa/brave.env").get("BRAVE_SEARCH_API_KEY")
    google_key = _read_env("/opt/lss-qa/google.env").get("GOOGLE_PLACES_KEY")
    if not brave_key:
        raise SystemExit("Missing Brave credential")
    rows = subprocess.check_output([
        "docker", "exec", "-i", "lss-integrated-qa-crm-postgres-1", "psql", "-XqAt",
        "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "lss_crm_qa",
    ], input="SELECT json_build_object('pack',pack,'query',query) FROM linkedin_queries_kb "
             "WHERE is_active AND meta->>'source'='sistenovo-416' ORDER BY priority DESC,id", text=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    summary = []
    for line in rows.splitlines():
        item = json.loads(line)
        pack, query = item["pack"], item["query"]
        candidates, metrics = discover_pack(pack, query, brave_key, google_key)
        payload = {"pack": pack, "query": query, "refreshed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   "metrics": metrics, "candidates": candidates}
        tmp = CACHE_DIR / f"{pack}.json.tmp"
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, CACHE_DIR / f"{pack}.json")
        summary.append({"pack": pack, "candidates": len(candidates), **metrics})
    print(json.dumps(summary))


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--refresh"]:
        refresh_host()
    else:
        raise SystemExit("Usage: hybrid_discovery.py --refresh")
