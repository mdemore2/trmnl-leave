"""Opt-in lookup from Best Coffee Roaster's public, keyless catalogue.

Only explicit editor searches contact the provider. No catalogue result is saved
until the user reviews the fields and uses the existing Save display action.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from functools import lru_cache
from uuid import UUID

from .model import KLATCH_EXAMPLE, CoffeeLayout

BASE = "https://oaztfhjtlfauzsnbwwde.supabase.co/functions/v1/agent-api"
MAX_REPLY = 256_000
VERIFIED_KLATCH_ID = UUID("4607dc3b-3d97-4414-a061-98e2e1ecda17")
COUNTRIES = {
    "BR": "Brazil", "CO": "Colombia", "CR": "Costa Rica", "EC": "Ecuador",
    "ET": "Ethiopia", "GT": "Guatemala", "HN": "Honduras", "ID": "Indonesia",
    "KE": "Kenya", "MX": "Mexico", "NI": "Nicaragua", "PA": "Panama",
    "PE": "Peru", "RW": "Rwanda", "SV": "El Salvador", "TZ": "Tanzania",
    "UG": "Uganda", "US": "United States", "YE": "Yemen",
}


class LookupUnavailable(Exception):
    """Network, provider, or response-format problem (no private details to UI)."""


class LookupNotFound(Exception):
    """A selected catalogue ID has disappeared."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _request_json(path: str, params: dict | None = None) -> dict:
    """Request only fixed provider paths; bound time, response size, redirects."""
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    return _fetch_json(url, int(time.monotonic() // 300))


@lru_cache(maxsize=128)
def _fetch_json(url: str, five_minute_bucket: int) -> dict:
    """Bounded five-minute in-memory cache for explicit user requests."""
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "trmnl-leave/coffee-lookup"})
    try:
        with urllib.request.build_opener(_NoRedirect()).open(request, timeout=6) as response:
            if response.headers.get_content_type() != "application/json":
                raise LookupUnavailable()
            raw = response.read(MAX_REPLY + 1)
        if len(raw) > MAX_REPLY:
            raise LookupUnavailable()
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise LookupUnavailable()
        return result
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise LookupNotFound() from exc
        raise LookupUnavailable() from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, UnicodeError) as exc:
        raise LookupUnavailable() from exc


def _text(value, limit: int = 120) -> str:
    if not isinstance(value, str):
        return ""
    text = " ".join(value.split())
    text = "".join(c for c in text if ord(c) >= 32 and ord(c) != 127 and not 0xD800 <= ord(c) <= 0xDFFF)
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def _country(value) -> str:
    code = _text(value, 80)
    return COUNTRIES.get(code.upper(), code)


def _origin(country, region) -> str:
    components = [_country(country), _text(region)]
    return _text(" · ".join(part for part in components if part))


def _url(value) -> str:
    if not isinstance(value, str) or len(value) > 512:
        return ""
    if any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        return ""
    try:
        url = urllib.parse.urlsplit(value)
        valid = url.scheme == "https" and url.hostname and not url.username and not url.password
    except ValueError:
        return ""
    if valid:
        return value
    return ""


def search_coffees(q: str) -> dict:
    data = _request_json("/coffees", {"q": q, "limit": 8})
    results = data.get("results")
    if not isinstance(results, list):
        raise LookupUnavailable()
    matches = []
    for item in results[:8]:
        if not isinstance(item, dict):
            continue
        try:
            identity = str(UUID(str(item.get("id"))))
        except ValueError:
            continue
        name = _text(item.get("title"))
        if not name:
            continue
        matches.append({
            "id": identity, "coffee_name": name,
            "roaster": _text(item.get("roaster")),
            "origin": _origin(item.get("origin"), item.get("region")),
            "source_url": f"{BASE}/coffees/{identity}",
        })
    return {"results": matches}


def lookup_coffee(identity: UUID) -> dict:
    data = _request_json(f"/coffees/{identity}")
    if str(data.get("id")) != str(identity):
        raise LookupUnavailable()
    name = _text(data.get("title"))
    if not name:
        raise LookupUnavailable()
    source = _url(data.get("product_url"))
    product = urllib.parse.urlsplit(source)
    roaster = data.get("roaster")
    roaster = roaster if isinstance(roaster, dict) else {}
    if (identity == VERIFIED_KLATCH_ID
            and name == "Guatemala Huehuetenango Rio Azul SHB EP"
            and _text(roaster.get("name")) == "Klatch Coffee"
            and _text(roaster.get("domain")) == "klatchcoffee.com"
            and product.hostname in ("klatchcoffee.com", "www.klatchcoffee.com")
            and product.path.rstrip("/") == "/products/guatemala-huehuetenango-rio-azul-shb-ep"):
        # This one exact product has a separately verified roaster snapshot.
        # The catalogue lists only one region and omits notes on one duplicate.
        return {"coffee": KLATCH_EXAMPLE.model_dump(), "source_url": source, "source_kind": "roaster"}
    origin = data.get("origin")
    origin = origin if isinstance(origin, dict) else {}
    notes = data.get("tasting_notes")
    notes = " · ".join(_text(item) for item in notes if isinstance(item, str)) if isinstance(notes, list) else ""
    coffee = CoffeeLayout(
        coffee_name=name,
        roaster=_text(roaster.get("name")),
        origin=_origin(origin.get("country"), origin.get("region")),
        producer="", variety="", roast_level="",
        process=_text(origin.get("process")),
        tasting_notes=_text(notes, 180), roast_date="", brew_method="",
    )
    return {"coffee": coffee.model_dump(), "source_url": source or f"{BASE}/coffees/{identity}",
            "source_kind": "product" if source else "catalogue"}
