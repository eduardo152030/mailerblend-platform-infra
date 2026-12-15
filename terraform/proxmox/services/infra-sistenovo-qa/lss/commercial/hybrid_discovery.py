"""Hybrid discovery for QA driven by Knowledge Base criteria (Brave Search + Google Places).

Runs on the CT637 host (--refresh) because Docker networks are egress-isolated.
No LinkedIn requests, no scraping of restricted pages, conservative daily caps.
"""
import datetime
import fcntl
import hashlib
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
MADRID = ZoneInfo("Europe/Madrid")
AUTHORIZED_LOCATIONS = {"barcelona", "girona", "tarragona", "lleida"}
QUERY_HISTORY = LEDGER_ROOT / "query-history.json"

ROLE_WORDS = ("CEO", "COO", "fundador", "fundadora", "socio fundador", "socia fundadora",
              "socio", "socia", "gerente", "director general", "director", "directora",
              "abogada", "logistics director", "director de logistica")
COMPANY_STOPWORDS = {
    "agencia", "logistica", "logística", "industria", "abogados", "despacho", "servicios",
    "socio fundador", "socia fundadora", "logistics director", "director de logistica",
    "director", "directora", "ceo", "coo", "gerente", "fundador", "fundadora", "autónomo",
    "clínica", "clinica", "consultoría", "consultoria", "asesoría", "asesoria", "ecommerce", "agencia de marketing", "agencia marketing", "despacho de abogados",
    "marketing", "publicidad", "software", "bufete", "empresa", "pyme", "pymes", "sme", "smes",
}
LINKEDIN_RE = re.compile(r"^/in/([a-zA-Z0-9._%~-]{2,100})/?$")


def _norm(text: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", (text or "").casefold()) if not unicodedata.combining(c))


def parse_kb_criteria(pack: str, query: str, icp_roles: str = "") -> dict:
    """Parse '(roles) AND (sectors) AND Location' from the active Knowledge Base query."""
    parts = [p.strip() for p in re.split(r"\s+and\s+", query, flags=re.I)]
    def _words(group: str) -> list[str]:
        return [w.strip().strip('"') for w in re.split(r"\s+or\s+", group.strip("() "), flags=re.I) if w.strip().strip('"')]
    roles = _words(parts[0]) if parts else []
    sectors = _words(parts[1]) if len(parts) > 1 else []
    location = parts[2].strip('"') if len(parts) > 2 else "Barcelona"
    for role in re.split(r"[,/]|\s+o\s+", icp_roles or ""):
        role = role.strip()
        if len(role) > 2 and role not in roles:
            roles.append(role)
    return {"pack": pack, "roles": roles, "sectors": sectors, "location": location}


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


def _reserve(provider: str, key: str, subcap: int | None = None, pack: str = "") -> bool:
    folder = LEDGER_ROOT / datetime.datetime.now(MADRID).date().isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    cap = min(subcap or MAX_BRAVE_PER_DAY, MAX_BRAVE_PER_DAY) if provider == "brave" else MAX_PLACES_PER_DAY
    with (folder / ".lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if len(list(folder.glob(f"{provider}-*.json"))) >= (MAX_BRAVE_PER_DAY if provider == "brave" else MAX_PLACES_PER_DAY):
            return False
        if subcap and pack and len(list(folder.glob(f"{provider}-{pack}-*.json"))) >= subcap:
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


def brave_search(query: str, api_key: str, count: int = 5, subcap: int | None = None, pack: str = "") -> tuple[list[dict], bool | None]:
    import hashlib
    query = query.strip()[:200]
    if not query:
        return [], False
    safe = ((pack + "-") if pack else "") + re.sub(r'[^a-zA-Z0-9áéíóúñüç .,()":-]', "_", query)[:65] + "-" + hashlib.sha256(query.encode()).hexdigest()[:10]
    cached = _cached("brave", safe)
    if cached is not None:
        return cached, False
    if not _reserve("brave", safe, subcap=subcap, pack=pack):
        return [], None
    data = _http_json(BRAVE_URL, {"X-Subscription-Token": api_key, "Accept": "application/json"},
                      params={"q": query, "count": count, "country": "es", "search_lang": "es"})
    rows = (data or {}).get("web", {}).get("results", [])[:count]
    if data is not None:
        _finish("brave", safe, rows)
    return rows, True


def places_search(criteria: dict, api_key: str, expand_locations: bool = False) -> tuple[list[dict], bool, str]:
    loc = criteria["location"]
    sector = (criteria["sectors"] or ["empresa"])[0]
    term = f"{sector} {loc}"
    safe_term = hashlib.sha256(term.encode()).hexdigest()[:20]
    cached = _cached("places", safe_term)
    if cached is not None:
        return cached, False, term
    if not _reserve("places", safe_term):
        return [], None, term
    data = _http_json(PLACES_URL, {
        "X-Goog-Api-Key": api_key, "Content-Type": "application/json",
        "X-Goog-FieldMask": "places.id,places.displayName,places.websiteUri,places.businessStatus,places.formattedAddress",
    }, body={"textQuery": term, "pageSize": 5, "languageCode": "es", "regionCode": "ES"})
    places = (data or {}).get("places", [])[:5]
    if data is not None:
        _finish("places", safe_term, places)
    return places, True, term


def _clean_person(text: str) -> str | None:
    text = html.unescape(re.sub(r"\s+", " ", text or "")).strip(" -|·•:,\n")
    text = re.sub(r"^(?:el sr\.|la sra\.|sr\.|sra\.|don|doña)\s+", "", text, flags=re.I)
    if not (6 <= len(text) <= 70) or not (2 <= len(text.split()) <= 4):
        return None
    if not all(re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ'-]+", w) for w in text.split()):
        return None
    if _norm(text.split()[0]) in {"equipo", "contacto", "inicio", "quienes", "nosotros", "about", "socio", "socia", "fundador", "director", "agencia"}:
        return None
    return text


def _valid_company(text: str) -> str | None:
    company = re.sub(r"\s*\|.*$", "", html.unescape(text or "")).strip(" -·•")
    norm = _norm(company)
    if not (2 <= len(company) <= 90) or norm in COMPANY_STOPWORDS or norm in {_norm(r) for r in ROLE_WORDS}:
        return None
    if any(w in norm for w in ("metropolitan", "spain", "españa", "catalonia", "profile", "greater ")):
        return None
    return company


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


def extract_candidates(pack: str, query: str, brave_rows: list[dict], company_domains: set[str] | None = None,
                       require_location: bool = True, effective_query: str = "", icp_roles: str = "", expand_locations: bool = False) -> list[dict]:
    """Parse public LinkedIn /in/ results; reject candidates without a validated company."""
    criteria = parse_kb_criteria(pack, query, icp_roles)
    q_norm = _norm(query)
    roles = list(dict.fromkeys([r for r in ROLE_WORDS if _norm(r) in q_norm] + [r for r in criteria["roles"] if _norm(r) != q_norm])) or list(ROLE_WORDS)
    sectors = list(criteria["sectors"]) or ["agencia", "marketing", "despacho", "logística"]
    results = []
    for row in brave_rows:
        slug = _parse_linkedin(row.get("url", ""))
        if not slug or slug.startswith(("lss-", "eo-barcelona", "founder-ceo", "siccomunicacio")):
            continue
        title = html.unescape(row.get("title", ""))
        desc = html.unescape(row.get("description", ""))
        parts = re.split(r"\s+-\s+", title.split("|")[0].strip())
        name = _clean_person(parts[0] if parts else "")
        if not name or _norm(name.split()[0]) in {"el", "la", "los", "las", "nuestro", "nuestra", "equipo", "abogada", "ceo", "founder"}:
            continue
        combined = _norm(title + " " + desc)
        head_role = _norm(parts[1]).replace("direccion de ", "director de ").replace("direccion general", "director general") if len(parts) >= 2 else ""
        if head_role and re.match(r"^(?:executive\s+)?(analista|asociad[oa]|tecnic[oa]|especialista|becari[oa]|junior|asistente|assistant|secretari[oa]|adjunt[oa]|ayudante|asesor[oa]|consejer[oa]|colaborador[oa])\b", head_role):
            continue
        if head_role.startswith(("ex ", "former ", "antiguo ", "ex-")):
            continue
        ordered_roles = sorted(roles, key=lambda r: len(_norm(r)), reverse=True)
        role = next((r for r in ordered_roles if re.match(r"^(?:socia?|fundador(?:a)?|gerente\s+de\s+)?" + re.escape(_norm(r)) + r"\b", head_role)), None)
        if not role and len(parts) >= 2:
            continue
        if not role:
            desc_norm = _norm(desc).split("|")[0].strip()
            if re.match(r"^(?:executive\s+)?(analista|asociad[oa]|tecnic[oa]|especialista|asistente|assistant|secretari[oa]|adjunt[oa]|ayudante|asesor[oa]|responsable)\b", desc_norm):
                continue
            role = next((r for r in ordered_roles if re.match(r"^(?:socia?|fundador(?:a)?)?\s*" + re.escape(_norm(r)) + r"\b", desc_norm)), None)
        if not role:
            continue
        synonyms = {
            "GUARDIAN": [("abogados", ("abogados", "advocats", "legal", "abogada", "bufete")), ("despacho", ("despacho", "bufete")), ("clínica", ("clinica", "clínica")), ("pyme", ("pyme", "pymes", "empresa"))],
            "MOTOR": [("agencia", ("agencia", "marketing", "comunicacio", "comunicación", "media", "digital")), ("servicios", ("servicios", "consulting", "consultoria"))],
            "FORTALEZA": [("logística", ("logistica", "logística", "logistics", "fulfillment")), ("industria", ("industria", "industrial"))],
        }
        sector = next((s for s in sectors if _norm(s) in combined or re.sub(r"s\b", "", _norm(s)) in combined), None) or next(
            (label for label, words in synonyms.get(pack, []) if any(_norm(w) in combined for w in words)), None)
        if not sector:
            continue
        q_locs = re.findall(r'"([^"]+)"$', effective_query) if effective_query else []
        location_norm = _norm(q_locs[0] if q_locs else criteria["location"])
        if require_location and location_norm not in combined:
            continue
        company = _valid_company(parts[-1]) if len(parts) >= 3 else None
        if not company:
            m = re.search(r"(?:socia? fundador(?:a)?(?: de)?|socia? directora? en|ceo (?:de|at)|director(?:a)? de \w+ en) ([A-ZÁÉÍÓÚÑ][\w&.-]+(?: [A-ZÁÉÍÓÚÑ][\w&.-]+){0,2})", title + " " + desc, re.I)
            company = _valid_company(m.group(1)) if m else None
        sector_vocab = {"marketing", "digital", "comunicacion", "comunicación", "agencia", "servicios", "logistica", "logística", "logistics", "industria", "abogados", "despacho", "clinica", "clínica", "consultoria", "consultoría", "asesoria", "asesoría", "pyme", "ecommerce", "software", "publicidad", "legal", "de", "del", "la", "el", "y", "en", "consulting", "group", "grupo", "financieros", "financiera", "financiero", "barcelona", "girona", "tarragona", "lleida", "hospitalet", "badalona", "terrassa", "sabadell", "informaticos", "informáticos", "informatica", "informática", "tecnologia", "tecnología", "limpieza", "seguridad", "transporte", "construccion", "construcción", "hosteleria", "hostelería", "turismo", "salud", "dental", "medica", "médica", "fisioterapia", "gestoria", "gestoría", "inmobiliaria", "formacion", "formación", "recursos", "humanos", "rrhh", "contabilidad", "laboral", "penal", "civil", "mercantil", "viajes", "turismo", "events", "eventos", "studio", "estudio", "global", "partner", "partners", "ingenieria", "ingeniería", "arquitectura", "arquitecto", "arquitectos", "diseno", "diseño", "auditoria", "auditoría", "energia", "energía", "renovable", "renovables", "traduccion", "traducción", "comercio electronico", "comercio electrónico", "sector"}
        generic_prefixes = ("agencia", "despacho", "bufete", "clinica", "clínica", "consultoria", "consultoría",
                            "asesoria", "asesoría", "empresa", "logistica", "logística", "industria", "marketing", "publicidad", "servicios", "servicio", "comercio", "sector")
        for sec in criteria["sectors"]:
            for w in _norm(sec).split():
                sector_vocab.update({w, w + "s", re.sub(r"s$", "", w)})
        if not company or _norm(company).startswith(generic_prefixes) or _norm(company) in AUTHORIZED_LOCATIONS or all(w in sector_vocab for w in re.split(r"[\s/]+", _norm(company))):
            continue
        slug_tokens = set(re.split(r"[._%-]+", _norm(slug)))
        name_tokens = [t for t in _norm(name).split() if len(t) > 2]
        if not name_tokens or _norm(name).split()[0] not in slug_tokens or sum(1 for t in name_tokens if t in slug_tokens) < min(2, len(name_tokens)):
            continue
        results.append({
            "full_name": name, "title": role.capitalize(), "company": company,
            "industry": sector, "size": None,
            "linkedin_url": "https://www.linkedin.com/in/" + slug,
            "source": "BRAVE_SEARCH", "corporate_url": "", "query": query, "effective_query": effective_query,
        })
    return results


def _query_rotation(criteria: dict, expand_locations: bool, limit: int = 6) -> list[str]:
    """Build dynamic Brave + Places queries from KB, least-recently-used first."""
    short_roles = [f'"{r}"' if len(r.split()) > 1 else r for r in criteria["roles"]] or ["CEO"]
    sectors = criteria["sectors"] or ["servicios"]
    locations = [criteria["location"]] if not expand_locations else list(dict.fromkeys([criteria["location"], "Girona", "Tarragona", "Lleida"]))
    history = json.loads(QUERY_HISTORY.read_text(encoding="utf-8")) if QUERY_HISTORY.exists() else []
    last_used = {h["query"]: h["executed_at"] for h in history[-500:]}
    plan = []
    for role in short_roles:
        for loc in locations:
            for sector in sectors:
                plan.append(f"places:{sector} {loc}")
                plan.append(f'site:linkedin.com/in {role} "{sector}" "{loc}"')
    plan.sort(key=lambda q: last_used.get(q, ""))
    return plan


def _record_queries(queries: list[str]) -> None:
    QUERY_HISTORY.parent.mkdir(parents=True, exist_ok=True)
    history = json.loads(QUERY_HISTORY.read_text(encoding="utf-8")) if QUERY_HISTORY.exists() else []
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    history.extend({"query": q, "executed_at": now} for q in queries)
    tmp = QUERY_HISTORY.with_suffix(".tmp")
    tmp.write_text(json.dumps(history[-500:], ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, QUERY_HISTORY)


def _company_matches(candidate_company: str, place_name: str, place_url: str) -> bool:
    def _clean(v: str) -> str:
        return re.sub(r"\s+(sl|sa|slp|sccl|sociedad limitada|s\.l\.?|s\.a\.?)$", "", _norm(v)).strip()
    cc, pn = _clean(candidate_company), _clean(place_name)
    domain = _norm(urlsplit(place_url or "").hostname or "").replace("www.", "").split(".")[0]
    generic = {"digital", "marketing", "logistica", "logistics", "consulting", "group", "grupo", "abogados", "legal", "media", "consultoria"}
    shared = {"wordpress", "wixsite", "weebly", "webnode", "blogspot", "github", "netlify", "vercel"}
    host_parts = (urlsplit(place_url or "").hostname or "").lower().split(".")
    if any(p in shared for p in host_parts[:-1]) and cc != pn:
        return False
    return cc == pn or (len(domain) >= 4 and domain == cc.replace(" ", ""))


def discover_pack(pack: str, query: str, brave_key: str, google_key: str | None,  # noqa: C901
                  icp_roles: str = "", expand_locations: bool = False, replenish: bool = False, pack_count: int = 3) -> tuple[list[dict], dict]:
    """KB-driven rotation of Brave queries complemented with Google Places company lookups."""
    criteria = parse_kb_criteria(pack, query, icp_roles)
    metrics = {"brave_queries": 0, "places_calls": 0, "cache_hits": 0, "quota_rejected": 0}
    plan = [q for q in _query_rotation(criteria, expand_locations) if google_key or not q.startswith("places:")]
    plan = plan[:(max(6, 18 // max(1, pack_count)) if replenish else 3)]
    executed = []
    by_url = {}
    url_queries = {}
    places_done = False
    for bq in plan:
        if len(by_url) >= 10:
            break
        if bq.startswith("places:"):
            if places_done or not google_key:
                continue
            places_done = True
            term = bq[len("places:"):]
            sector_part = next((sec for sec in criteria["sectors"] if term.startswith(sec + " ")), term.rsplit(" ", 1)[0])
            loc_part = term[len(sector_part) + 1:]
            places, ext, _ = places_search({"sectors": [sector_part], "location": loc_part}, google_key)
            if ext:
                executed.append(bq)
            metrics["places_calls" if ext is True else ("quota_rejected" if ext is None else "cache_hits")] += 1
            for place in places[:3]:
                cname = place.get("displayName", {}).get("text", "").split("|")[0].strip()
                pweb = place.get("websiteUri", "")
                site = urlsplit(pweb)
                if not cname or not site.hostname or any(b in site.hostname for b in ("facebook", "instagram", "google")):
                    continue
                lq = f'site:linkedin.com/in "{cname}" "{loc_part}"'
                extra, ext = brave_search(lq, brave_key, count=3, subcap=max(4, MAX_BRAVE_PER_DAY // max(1, pack_count)), pack=pack)
                if ext:
                    executed.append(lq)
                metrics["brave_queries" if ext is True else ("quota_rejected" if ext is None else "cache_hits")] += 1
                for item in extract_candidates(pack, query, extra, effective_query=lq, icp_roles=icp_roles, expand_locations=expand_locations):
                    u = item["linkedin_url"]
                    if _company_matches(item["company"], cname, pweb) and (u not in by_url or _company_matches(by_url[u]["company"], cname, pweb)):
                        item.update(source="GOOGLE_PLACES+BRAVE_SEARCH", place_id=place.get("id"),
                                    corporate_url=pweb if pweb.startswith("https://") else "")
                        if u in by_url:
                            if _company_matches(by_url[u]["company"], cname, pweb) and lq not in url_queries.get(u, set()):
                                url_queries.setdefault(u, set()).add(lq)
                                by_url[u].update(source="GOOGLE_PLACES+BRAVE_SEARCH", place_id=place.get("id"),
                                                 corporate_url=item["corporate_url"], corroborations=by_url[u].get("corroborations", 1) + 1)
                        else:
                            by_url[u] = item
            continue
        rows, ext = brave_search(bq, brave_key, count=10, subcap=max(4, MAX_BRAVE_PER_DAY // max(1, pack_count)), pack=pack)
        if ext:
            executed.append(bq)
        metrics["brave_queries" if ext is True else ("quota_rejected" if ext is None else "cache_hits")] += 1
        for item in extract_candidates(pack, query, rows, effective_query=bq, icp_roles=icp_roles, expand_locations=expand_locations):
            u = item["linkedin_url"]
            if u in by_url:
                if _norm(by_url[u]["company"]) == _norm(item["company"]) and bq not in url_queries.get(u, set()):
                    url_queries.setdefault(u, set()).add(bq)
                    by_url[u]["corroborations"] = by_url[u].get("corroborations", 1) + 1
            else:
                url_queries[u] = {bq}
                by_url[u] = item
    candidates = list(by_url.values())
    _record_queries(executed)
    return candidates[:10], metrics


def _read_env(path: str) -> dict:
    file = Path(path)
    return dict(line.split("=", 1) for line in file.read_text().splitlines() if "=" in line and not line.startswith("#")) if file.exists() else {}




def dispatch_owner_notifications() -> int:
    """Deliver pending owner alerts to QA EVA (mac-ai) using the host-local QA credential."""
    env_raw = subprocess.check_output(["docker", "exec", "agent-notifications-qa-agent-api-1", "env"], text=True)
    keys = json.loads(next(line.split("=", 1)[1] for line in env_raw.splitlines() if line.startswith("AGENT_NOTIFICATIONS_AGENT_KEYS=")))
    token = keys.get("mac-ai") or keys.get("automation")
    if not token:
        return 0
    pending = subprocess.check_output([
        "docker", "exec", "-i", "lss-integrated-qa-crm-postgres-1", "psql", "-XqAt", "-v", "ON_ERROR_STOP=1",
        "-U", "postgres", "-d", "lss_crm_qa",
    ], input="""SELECT json_build_object('id',id,'lead_id',metadata->>'lead_id','intent',metadata->>'intent')
               FROM linkedin_activity_log WHERE activity_type='OWNER_NOTIFICATION_REQUESTED'
               AND metadata->>'state'='PENDING_EVA' ORDER BY executed_at LIMIT 10""", text=True)
    delivered = 0
    for line in pending.splitlines():
        item = json.loads(line)
        payload = {"project": "linkedin-stealth-sourcing", "task_id": "lss416-" + item["lead_id"][:8],
                   "event": "TASK_COMPLETED", "status": "PASS", "title": "Oportunidad comercial LSS QA",
                   "summary": f"Lead aceptado requiere intervención humana ({item['intent']}). Revisar borrador en CRM QA.",
                   "idempotency_key": "eva-" + item["id"]}
        try:
            with _OPENER.open(Request("http://127.0.0.1:18122/internal/agent-notifications/v1/notifications",
                                      method="POST", data=json.dumps(payload).encode(),
                                      headers={"Content-Type": "application/json", "Authorization": "Bearer " + token,
                                               "X-Agent-Name": "mac-ai"}), timeout=15) as resp:
                body = json.loads(resp.read())
            nid = (body.get("notification") or body).get("notification_id", "")
            patch = json.dumps({"state": "DELIVERED_EVA", "notification_id": nid})
            subprocess.run([
                "docker", "exec", "-i", "lss-integrated-qa-crm-postgres-1", "psql", "-XqAt", "-v", "ON_ERROR_STOP=1",
                "-U", "postgres", "-d", "lss_crm_qa", "-v", "aid=" + item["id"], "-v", "patch=" + patch,
            ], input="UPDATE linkedin_activity_log SET metadata=metadata||:'patch'::jsonb WHERE id=:'aid'::uuid;",
                text=True, check=True, stdout=subprocess.DEVNULL)
            delivered += 1
        except Exception:
            continue
    return delivered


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
    ], input="""SELECT json_build_object('pack',q.pack,'query',q.query,
                 'icp_roles',(SELECT k.content->'decision_maker'->>'title' FROM linkedin_knowledge_base k
                              WHERE k.target_pack=q.pack AND k.category='ICP_DEFINITION'
                              AND k.subcategory='SISTENOVO_416' AND k.is_active LIMIT 1))
               FROM (SELECT DISTINCT ON (pack) pack,query,priority,id FROM linkedin_queries_kb
                     WHERE is_active AND meta->>'source'='sistenovo-416'
                     ORDER BY pack,priority DESC,id) q""", text=True)
    reserve_row = subprocess.check_output([
        "docker", "exec", "-i", "lss-integrated-qa-crm-postgres-1", "psql", "-XqAt",
        "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "lss_crm_qa",
    ], input="""SELECT count(*) FROM linkedin_leads l
               JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=l.id
               WHERE l.pack_candidate IN ('GUARDIAN','MOTOR','FORTALEZA')
                 AND s.relationship_status='NONE' AND s.qualification_status<>'DISQUALIFIED'
                 AND l.lead_score >= 50 AND l.company IS NOT NULL AND l.title IS NOT NULL
                 AND l.canonical_url NOT LIKE '%/lss-%'
              AND NOT EXISTS (SELECT FROM contactos ct WHERE ct.linkedin_url IS NOT NULL
                  AND substring(lower(ct.linkedin_url) from '/in/([a-z0-9._~-]+)') = substring(l.canonical_url from '/in/([a-z0-9._~-]+)')
                  AND (ct.estado IS DISTINCT FROM 'ACTIVO' OR ct.marketing_consent IS NOT TRUE OR ct.gdpr_consent IS NOT TRUE))
                 AND NOT EXISTS (SELECT FROM linkedin_action_events e WHERE e.linkedin_lead_id=l.id
                     AND e.event_type IN ('USER_REPORTED_SENT','EXTERNALLY_VERIFIED_SENT')
                     AND NOT EXISTS (SELECT FROM linkedin_action_events c WHERE c.supersedes_event_id=e.id))""",
        text=True).strip()
    reserve = int(reserve_row or "0")
    if reserve >= int(os.getenv("LSS_RESERVE_TARGET", "100")):
        print(json.dumps({"state": "RESERVE_TARGET_REACHED", "reserve": reserve}))
        return
    expand = reserve < int(os.getenv("LSS_RESERVE_EXPAND_BELOW", "20"))
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    summary = []
    for line in rows.splitlines():
        item = json.loads(line)
        pack, query = item["pack"], item["query"]
        candidates, metrics = discover_pack(pack, query, brave_key, google_key, item.get("icp_roles") or "", expand_locations=expand, replenish=reserve < int(os.getenv("LSS_RESERVE_REPLENISH_BELOW", "50")), pack_count=len(rows.splitlines()))
        criteria_hash = hashlib.sha256((query + "|" + (item.get("icp_roles") or "")).encode()).hexdigest()[:16]
        prev_file = CACHE_DIR / f"{pack}.json"
        if not candidates and prev_file.exists():
            prev = json.loads(prev_file.read_text(encoding="utf-8"))
            if prev.get("query") == query and prev.get("criteria_hash") == criteria_hash and bool(prev.get("expand_locations")) == expand:
                summary.append({"pack": pack, "candidates": 0, "preserved_previous_cache": True, **metrics})
                continue
        payload = {"pack": pack, "query": query, "criteria_hash": criteria_hash, "expand_locations": expand, "refreshed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   "metrics": metrics, "candidates": candidates}
        tmp = CACHE_DIR / f"{pack}.json.tmp"
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, CACHE_DIR / f"{pack}.json")
        summary.append({"pack": pack, "candidates": len(candidates), **metrics})
    summary.append({"eva_dispatched": dispatch_owner_notifications()})
    print(json.dumps(summary))


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--refresh"]:
        refresh_host()
    else:
        raise SystemExit("Usage: hybrid_discovery.py --refresh")
