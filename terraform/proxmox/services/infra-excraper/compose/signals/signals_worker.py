"""
signals-worker: Servicio de enriquecimiento de leads
Responsable de: Google Maps, PageSpeed, Web signals

Puerto: 3001
Arquitectura: infra-excraper (LXC 620) - 192.168.1.120:3001
"""
from flask import Flask, request, jsonify
import os
import requests
import hashlib
import hmac
import json
import ipaddress
from datetime import datetime
from typing import Optional, Dict
from urllib.parse import urlsplit
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32768
VALID_PACKS = frozenset({"GUARDIAN", "MOTOR", "FORTALEZA"})

PRODUCTION_PLACES_BASE_URL = "https://places.googleapis.com/v1/places:searchText"
PRODUCTION_PAGESPEED_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
QA_PROVIDER_ENV = ("LSS_QA_GOOGLE_PLACES_BASE_URL", "LSS_QA_PAGESPEED_URL")
QA_PROVIDER_HOSTS = frozenset({"mock-providers", "localhost", "127.0.0.1", "::1"})

# QA never inherits production credentials. The dedicated value is synthetic.
if os.getenv("LSS_PROVIDER_MODE", "production") == "qa":
    GOOGLE_PLACES_API_KEY = os.getenv("LSS_QA_PROVIDER_KEY", "")
    GOOGLE_PAGESPEED_API_KEY = GOOGLE_PLACES_API_KEY
else:
    GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_KEY", "")
    GOOGLE_PAGESPEED_API_KEY = os.getenv("PAGESPEED_KEY", "")


def provider_url(provider, path=""):
    """Return a fixed production URL or a strictly scoped local QA URL."""
    if provider not in {"places", "pagespeed"}:
        raise ValueError("unsupported provider")
    mode = os.getenv("LSS_PROVIDER_MODE", "production")
    if mode == "production":
        if any(os.getenv(name) for name in QA_PROVIDER_ENV):
            raise ValueError("QA endpoints are forbidden in production mode")
        base = PRODUCTION_PLACES_BASE_URL if provider == "places" else PRODUCTION_PAGESPEED_URL
    elif mode == "qa":
        name = "LSS_QA_GOOGLE_PLACES_BASE_URL" if provider == "places" else "LSS_QA_PAGESPEED_URL"
        base = os.getenv(name, "")
        parsed = urlsplit(base)
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("invalid QA provider port") from exc
        host = parsed.hostname
        if (parsed.scheme != "http" or host not in QA_PROVIDER_HOSTS or
                parsed.username is not None or parsed.password is not None or
                parsed.query or parsed.fragment or port == 0 or ".." in parsed.path.split("/")):
            raise ValueError("QA providers must use unauthenticated local HTTP endpoints")
        try:
            if host and ipaddress.ip_address(host).is_loopback is False:
                raise ValueError("QA provider IP must be loopback")
        except ValueError as exc:
            if host not in {"mock-providers", "localhost"}:
                raise ValueError("QA provider host is not allowed") from exc
    else:
        raise ValueError("unsupported provider mode")
    return base.rstrip("/") + ("/" + path.lstrip("/") if path else "")


def provider_configuration_error():
    """Validate all trusted provider configuration without exposing its values."""
    try:
        if os.getenv("LSS_PROVIDER_MODE", "production") == "qa":
            if not os.getenv("LSS_QA_PROVIDER_KEY"):
                return "missing dedicated QA provider credential"
            if os.getenv("GOOGLE_PLACES_KEY") or os.getenv("PAGESPEED_KEY"):
                return "production credentials are forbidden in QA"
        provider_url("places", "textsearch/json")
        provider_url("pagespeed")
    except ValueError:
        return "invalid provider configuration"
    return None


def normalize_company(data, allow_website=False):
    if not isinstance(data, dict):
        return None, "JSON object required"
    allowed = {"company", "location", "pack"} | ({"website"} if allow_website else set())
    if set(data) - allowed:
        return None, "unknown request field"
    company = data.get("company")
    if not isinstance(company, str) or not company.strip() or len(company.strip()) > 256:
        return None, "company must be a non-empty string of at most 256 characters"
    location = data.get("location", "")
    if not isinstance(location, str) or len(location.strip()) > 256:
        return None, "location must be a string of at most 256 characters"
    pack = data.get("pack", "GUARDIAN")
    if not isinstance(pack, str) or pack.strip().upper() not in VALID_PACKS:
        return None, "pack must be GUARDIAN, MOTOR or FORTALEZA"
    normalized = {"company": company.strip(), "location": location.strip(),
                  "pack": pack.strip().upper()}
    if allow_website:
        website = data.get("website")
        if website is not None and (not isinstance(website, str) or len(website.strip()) > 2048):
            return None, "website must be null or a string of at most 2048 characters"
        normalized["website"] = website.strip() or None if isinstance(website, str) else None
    return normalized, None


def normalized_request(path, data):
    if path == "/enrich/batch":
        if not isinstance(data, dict) or set(data) != {"companies"}:
            return None, "companies object required"
        companies = data["companies"]
        if not isinstance(companies, list) or not 1 <= len(companies) <= 20:
            return None, "companies must contain 1-20 items"
        normalized = []
        for item in companies:
            value, error = normalize_company(item)
            if error:
                return None, error
            normalized.append(value)
        return {"companies": normalized}, None
    return normalize_company(data, allow_website=path == "/enrich")


@app.before_request
def require_enrichment_identity():
    """Authenticate before parsing input, validating providers or calling them."""
    if request.endpoint == "health":
        return None
    expected = os.getenv("ENRICHMENT_API_TOKEN", "")
    provided = request.headers.get("X-Enrichment-Token", "")
    if not expected or not provided or not hmac.compare_digest(provided, expected):
        return jsonify({"error": "unauthorized"}), 401
    if provider_configuration_error():
        return jsonify({"error": "provider configuration unavailable"}), 503
    if request.method == "POST":
        if not request.is_json:
            return jsonify({"error": "application/json required"}), 415
        data = request.get_json(silent=True)
        normalized, error = normalized_request(request.path, data)
        if error:
            return jsonify({"error": error}), 400
        request.enrichment_data = normalized
    return None


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify({"error": "JSON body exceeds 32768 bytes"}), 413


# ============================================================
# HELPER: Hash de señales
# ============================================================

def hash_signals(data: Dict) -> str:
    """Genera hash de señales para detectar cambios."""
    json_str = json.dumps(data, sort_keys=True)
    return hashlib.sha256(json_str.encode()).hexdigest()[:16]


# ============================================================
# GOOGLE PLACES API
# ============================================================

def search_place_by_company(company_name: str, location: str = "") -> Optional[Dict]:
    """
    Busca una empresa en Google Places API.
    Retorna el primer resultado o None.
    """
    if not GOOGLE_PLACES_API_KEY:
        return None
    
    query = f"{company_name} {location}".strip()
    
    if os.getenv("LSS_PROVIDER_MODE", "production") == "production":
        # Request the consumer fields once. Do not fetch a second Details SKU.
        fields = ("id", "displayName", "formattedAddress", "rating", "userRatingCount",
                  "types", "websiteUri", "nationalPhoneNumber", "businessStatus", "photos")
        url = provider_url("places")
        try:
            response = requests.post(url, json={"textQuery": query, "pageSize": 1, "languageCode": "es"},
                                     headers={"X-Goog-Api-Key": GOOGLE_PLACES_API_KEY,
                                              "X-Goog-FieldMask": ",".join("places." + f for f in fields)},
                                     timeout=10, allow_redirects=False)
            if response.status_code != 200:
                return None
            row = response.json()["places"][0]
            if not isinstance(row.get("id"), str) or not row["id"].strip():
                return None
            return {"place_id": row["id"], "name": row.get("displayName", {}).get("text"),
                    "formatted_address": row.get("formattedAddress"), "rating": row.get("rating"),
                    "user_ratings_total": row.get("userRatingCount"), "types": row.get("types", []),
                    "website": row.get("websiteUri"), "formatted_phone_number": row.get("nationalPhoneNumber"),
                    "business_status": row.get("businessStatus"), "photos": row.get("photos", [])}
        except (requests.RequestException, ValueError, KeyError, TypeError, IndexError, AttributeError):
            return None

    url = provider_url("places", "textsearch/json")
    params = {
        "query": query,
        "key": GOOGLE_PLACES_API_KEY
    }
    
    try:
        response = requests.get(url, params=params, timeout=10, allow_redirects=False)
        response.raise_for_status()
        data = response.json()
        
        results = data.get("results")
        if data.get("status") == "OK" and isinstance(results, list) and results:
            first = results[0]
            if (isinstance(first, dict) and isinstance(first.get("place_id"), str)
                    and first["place_id"].strip()):
                return first
        
        return None
    except Exception:
        print("Google Places search failed")
        return None


def get_place_details(place_id: str) -> Optional[Dict]:
    """
    Obtiene detalles completos de un place usando su place_id.
    """
    if not isinstance(place_id, str) or not place_id.strip():
        return None
    if not GOOGLE_PLACES_API_KEY:
        return None
    
    if os.getenv("LSS_PROVIDER_MODE", "production") != "qa":
        return None
    url = provider_url("places", "details/json")
    params = {
        "place_id": place_id,
        "fields": "place_id,name,formatted_address,rating,user_ratings_total,types,website,formatted_phone_number,opening_hours,photos,business_status,price_level",
        "key": GOOGLE_PLACES_API_KEY
    }
    
    try:
        response = requests.get(url, params=params, timeout=10, allow_redirects=False)
        response.raise_for_status()
        data = response.json()
        
        if data.get("status") == "OK":
            return data.get("result")
        
        return None
    except Exception:
        print("Google Places details failed")
        return None


def calculate_places_score(place_data: Dict, pack: str) -> int:
    """
    Calcula puntos adicionales basados en Google Maps data.
    """
    score = 0
    
    # Pesos por pack
    if pack == "GUARDIAN":
        weights = {
            "rating_4_5_plus": 15,
            "rating_4_0_plus": 10,
            "reviews_10_50": 10,
            "reviews_51_100": 15,
            "reviews_100_plus": 20,
            "photos_count_10_plus": 10,
            "has_website": 5,
            "operational": 5
        }
    elif pack == "MOTOR":
        weights = {
            "rating_4_5_plus": 20,
            "rating_4_0_plus": 10,
            "reviews_50_100": 15,
            "reviews_100_500": 20,
            "reviews_500_plus": 25,
            "photos_count_20_plus": 15,
            "has_website": 10,
            "operational": 5
        }
    elif pack == "FORTALEZA":
        weights = {
            "rating_4_0_plus": 25,
            "reviews_100_plus": 30,
            "photos_count_30_plus": 20,
            "has_website": 10,
            "operational": 5
        }
    else:
        weights = {}
    
    # Rating
    rating = place_data.get("rating", 0)
    if rating >= 4.5:
        score += weights.get("rating_4_5_plus", 15)
    elif rating >= 4.0:
        score += weights.get("rating_4_0_plus", 10)
    
    # Reviews
    reviews = place_data.get("user_ratings_total", 0)
    if reviews >= 500:
        score += weights.get("reviews_500_plus", 25)
    elif reviews >= 100:
        score += weights.get("reviews_100_plus", 20)
    elif reviews >= 50:
        score += weights.get("reviews_50_100", 15)
    elif reviews >= 10:
        score += weights.get("reviews_10_50", 10)
    
    # Photos
    photos_count = len(place_data.get("photos", []))
    if photos_count >= 30:
        score += weights.get("photos_count_30_plus", 20)
    elif photos_count >= 20:
        score += weights.get("photos_count_20_plus", 15)
    elif photos_count >= 10:
        score += weights.get("photos_count_10_plus", 10)
    
    # Website
    if place_data.get("website"):
        score += weights.get("has_website", 10)
    
    # Business status
    if place_data.get("business_status") == "OPERATIONAL":
        score += weights.get("operational", 5)
    
    return score


# ============================================================
# PAGESPEED INSIGHTS API
# ============================================================

def get_pagespeed_insights(url: str) -> Optional[Dict]:
    """
    Obtiene métricas de PageSpeed Insights para una URL.
    """
    if not GOOGLE_PAGESPEED_API_KEY:
        return None
    
    api_url = provider_url("pagespeed")
    params = {
        "url": url,
        "strategy": "mobile",  # mobile o desktop
        "category": "performance"
    }
    
    try:
        response = requests.get(api_url, params=params, headers={"X-Goog-Api-Key": GOOGLE_PAGESPEED_API_KEY},
                                timeout=90, allow_redirects=False)
        response.raise_for_status()
        data = response.json()
        
        # Extraer métricas clave
        lighthouse = data.get("lighthouseResult", {})
        audits = lighthouse.get("audits", {})
        
        return {
            "performance_score": lighthouse.get("categories", {}).get("performance", {}).get("score", 0) * 100,
            "lcp": audits.get("largest-contentful-paint", {}).get("numericValue"),
            "fid": audits.get("max-potential-fid", {}).get("numericValue"),
            "cls": audits.get("cumulative-layout-shift", {}).get("numericValue"),
            "fcp": audits.get("first-contentful-paint", {}).get("numericValue"),
            "opportunities": len([
                a for a in audits.values() 
                if a.get("details", {}).get("type") == "opportunity"
            ])
        }
    except Exception:
        print("PageSpeed request failed")
        return None


# ============================================================
# WEB SCRAPING BÁSICO
# ============================================================

def qa_web_url(url):
    """Prevent request-controlled SSRF outside local synthetic QA providers."""
    parsed = urlsplit(url)
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("invalid QA web port") from exc
    if (parsed.scheme != "http" or parsed.hostname not in QA_PROVIDER_HOSTS or
            parsed.username is not None or parsed.password is not None or parsed.fragment or
            port == 0 or ".." in parsed.path.split("/")):
        raise ValueError("QA web signals require a local HTTP endpoint")
    return url


def get_web_signals(url: str) -> Optional[Dict]:
    """
    Scraping ligero: title, meta, CMS hints, stack hints.
    """
    if os.getenv("LSS_PROVIDER_MODE", "production") == "qa":
        try:
            url = qa_web_url(url)
        except ValueError:
            return {"reachable": False, "error": "Provider enrichment unavailable"}
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; SignalsBot/1.0)"
        }
        response = requests.get(url, headers=headers, timeout=10, allow_redirects=False)
        response.raise_for_status()
        
        html = response.text.lower()
        
        # Detectar CMS/stack básico
        cms_hints = []
        if "wp-content" in html or "wordpress" in html:
            cms_hints.append("WordPress")
        if "shopify" in html:
            cms_hints.append("Shopify")
        if "wix" in html:
            cms_hints.append("Wix")
        if "squarespace" in html:
            cms_hints.append("Squarespace")
        
        return {
            "reachable": True,
            "status_code": response.status_code,
            "cms_hints": cms_hints,
            "has_ssl": url.startswith("https://"),
            "content_length": len(html)
        }
    except Exception:
        print("Web signals request failed")
        return {
            "reachable": False,
            "error": "Provider enrichment unavailable"
        }


# ============================================================
# ENDPOINT: /health
# ============================================================

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({
        "status": "healthy",
        "service": "signals-worker",
        "version": "1.1.0"
    })


# ============================================================
# ENDPOINT: /enrich (principal)
# ============================================================

@app.route('/enrich', methods=['POST'])
def enrich_company():
    """
    Enriquece una empresa con todas las señales disponibles.
    
    Body:
    {
        "company": "Clínica Dental López",
        "location": "Madrid, Spain",
        "website": "https://clinicalopez.com",
        "pack": "GUARDIAN"
    }
    
    Response:
    {
        "enriched": true,
        "signals": {
            "google_places": {...},
            "pagespeed": {...},
            "web": {...}
        },
        "score_boost": 35,
        "signal_hash": "abc123..."
    }
    """
    data = request.enrichment_data
    
    company = data.get('company')
    location = data.get('location', '')
    website = data.get('website')
    pack = data.get('pack', 'GUARDIAN')
    
    if not company:
        return jsonify({"error": "company is required"}), 400
    
    result = {
        "enriched": False,
        "signals": {},
        "score_boost": 0,
        "timestamp": datetime.now().isoformat()
    }
    
    # 1. Google Places
    if GOOGLE_PLACES_API_KEY:
        place_result = search_place_by_company(company, location)
        
        if place_result:
            place_id = place_result.get("place_id")
            place_details = place_result if "business_status" in place_result else get_place_details(place_id)
            
            if place_details:
                result["signals"]["google_places"] = {
                    "place_id": place_id,
                    "name": place_details.get("name"),
                    "rating": place_details.get("rating"),
                    "user_ratings_total": place_details.get("user_ratings_total"),
                    "types": place_details.get("types", []),
                    "website": place_details.get("website"),
                    "phone": place_details.get("formatted_phone_number"),
                    "address": place_details.get("formatted_address"),
                    "business_status": place_details.get("business_status"),
                    "photos_count": len(place_details.get("photos", []))
                }
                
                # Calcular score boost
                score_boost = calculate_places_score(place_details, pack)
                result["score_boost"] += score_boost
                result["signals"]["google_places"]["score_boost"] = score_boost
                result["enriched"] = True
    
    # 2. PageSpeed (si hay website)
    if website and GOOGLE_PAGESPEED_API_KEY:
        pagespeed_data = get_pagespeed_insights(website)
        
        if pagespeed_data:
            result["signals"]["pagespeed"] = pagespeed_data
            result["enriched"] = True
    
    # 3. Web signals (si hay website)
    if website:
        web_data = get_web_signals(website)
        
        if web_data:
            result["signals"]["web"] = web_data
            result["enriched"] = True
    
    # Generar hash de señales
    if result["signals"]:
        result["signal_hash"] = hash_signals(result["signals"])
    
    return jsonify(result)


# ============================================================
# ENDPOINT: /enrich/places (solo Google Places)
# ============================================================

@app.route('/enrich/places', methods=['POST'])
def enrich_places_only():
    """
    Solo Google Places (más rápido).
    
    Body:
    {
        "company": "Empresa SL",
        "location": "Barcelona",
        "pack": "MOTOR"
    }
    """
    data = request.enrichment_data
    
    company = data.get('company')
    location = data.get('location', '')
    pack = data.get('pack', 'GUARDIAN')
    
    if not company:
        return jsonify({"error": "company is required"}), 400
    
    if not GOOGLE_PLACES_API_KEY:
        return jsonify({"error": "Google Places API key not configured"}), 503
    
    # Buscar
    place_result = search_place_by_company(company, location)
    
    if not place_result:
        return jsonify({
            "found": False,
            "message": f"No se encontró '{company}' en Google Places"
        }), 404
    
    # Obtener detalles
    place_id = place_result.get("place_id")
    place_details = place_result if "business_status" in place_result else get_place_details(place_id)
    
    if not place_details:
        return jsonify({"error": "Error getting place details"}), 500
    
    # Calcular score
    score_boost = calculate_places_score(place_details, pack)
    
    return jsonify({
        "found": True,
        "place_id": place_id,
        "data": {
            "name": place_details.get("name"),
            "rating": place_details.get("rating"),
            "user_ratings_total": place_details.get("user_ratings_total"),
            "types": place_details.get("types", []),
            "website": place_details.get("website"),
            "phone": place_details.get("formatted_phone_number"),
            "address": place_details.get("formatted_address"),
            "business_status": place_details.get("business_status")
        },
        "score_boost": score_boost,
        "signal_hash": hash_signals(place_details)
    })


# ============================================================
# ENDPOINT: /enrich/batch (múltiples empresas)
# ============================================================

@app.route('/enrich/batch', methods=['POST'])
def enrich_batch():
    """
    Enriquece múltiples empresas en batch.
    
    Body:
    {
        "companies": [
            {"company": "Empresa 1", "location": "Madrid", "pack": "GUARDIAN"},
            {"company": "Empresa 2", "location": "Barcelona", "pack": "MOTOR"}
        ]
    }
    """
    data = request.enrichment_data
    companies = data.get('companies', [])
    
    if not companies or len(companies) > 20:
        return jsonify({"error": "companies array required (max 20)"}), 400
    
    results = []
    
    for company_data in companies:
        try:
            # Enriquecer cada una (solo Places por eficiencia)
            place_result = search_place_by_company(
                company_data.get('company'),
                company_data.get('location', '')
            )
            
            if place_result:
                place_id = place_result.get("place_id")
                place_details = place_result if "business_status" in place_result else get_place_details(place_id)
                
                if place_details:
                    score_boost = calculate_places_score(
                        place_details,
                        company_data.get('pack', 'GUARDIAN')
                    )
                    
                    results.append({
                        "company": company_data.get('company'),
                        "found": True,
                        "place_id": place_id,
                        "rating": place_details.get("rating"),
                        "reviews": place_details.get("user_ratings_total"),
                        "score_boost": score_boost
                    })
                else:
                    results.append({
                        "company": company_data.get('company'),
                        "found": False,
                        "error": "Details not found"
                    })
            else:
                results.append({
                    "company": company_data.get('company'),
                    "found": False,
                    "error": "Not found in Places"
                })
                
        except Exception:
            results.append({
                "company": company_data.get('company'),
                "found": False,
                "error": "Provider enrichment unavailable"
            })
    
    return jsonify({
        "total": len(companies),
        "enriched": len([r for r in results if r.get("found")]),
        "results": results
    })


# ============================================================
# MAIN
# ============================================================

if __name__ == '__main__':
    print("=" * 60)
    print("🔶 signals-worker starting...")
    print("=" * 60)
    print("Port: 3001")
    print(f"Google Places API: {'✅ Configured' if GOOGLE_PLACES_API_KEY else '❌ Not configured'}")
    print(f"PageSpeed API: {'✅ Configured' if GOOGLE_PAGESPEED_API_KEY else '❌ Not configured'}")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=3001, debug=False)