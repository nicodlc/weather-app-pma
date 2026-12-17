import httpx
from time import monotonic
from logging import getLogger
from src.settings import get_settings

logger = getLogger(__name__)

BASE_URL = "https://places.googleapis.com/v1"
CACHE_TTL_SECONDS = 24 * 60 * 60

SEARCH_FIELDS = ",".join([
    "places.id",
    "places.displayName",
    "places.formattedAddress",
    "places.location",
    "places.rating",
    "places.userRatingCount",
    "places.types",
    "places.googleMapsUri",
    "places.editorialSummary",
])

DETAIL_FIELDS = ",".join([
    "id",
    "displayName",
    "formattedAddress",
    "location",
    "rating",
    "userRatingCount",
    "types",
    "googleMapsUri",
    "websiteUri",
    "nationalPhoneNumber",
    "regularOpeningHours.weekdayDescriptions",
    "editorialSummary",
])

_cache: dict = {}

def _headers(field_mask: str) -> dict[str, str]:
    return {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": get_settings().places_api_key.get_secret_value(),
        "X-Goog-FieldMask": field_mask,
    }

def _check(resp: httpx.Response) -> dict:
    if resp.status_code != 200:
        error = resp.json().get("error", {}) if resp.content else {}
        status = error.get("status", "UNKNOWN")
        logger.error(f"Places request failed. Status: {resp.status_code}, reason: {status}")
        raise ValueError(f"Places error: {status}")
    return resp.json()

def _trim(place: dict) -> dict:
    return {
        "place_id": place.get("id"),
        "name": (place.get("displayName") or {}).get("text"),
        "address": place.get("formattedAddress"),
        "lat": (place.get("location") or {}).get("latitude"),
        "long": (place.get("location") or {}).get("longitude"),
        "rating": place.get("rating"),
        "rating_count": place.get("userRatingCount"),
        "types": place.get("types", []),
        "summary": (place.get("editorialSummary") or {}).get("text"),
        "maps_url": place.get("googleMapsUri"),
    }

async def _search(client: httpx.AsyncClient, text: str, max_results: int) -> list[dict]:
    try:
        resp = await client.post(
            f"{BASE_URL}/places:searchText",
            headers=_headers(SEARCH_FIELDS),
            json={"textQuery": text, "maxResultCount": max_results},
        )
    except httpx.RequestError as exc:
        logger.error(f"Places request failed: {type(exc).__name__}")
        raise
    return [_trim(p) for p in _check(resp).get("places", [])]

async def get_location_places(client: httpx.AsyncClient, location: str, attractions: int = 5):
    cache_key = f"{location.strip().lower()}:{attractions}"
    hit = _cache.get(cache_key)
    if hit and hit[0] > monotonic():
        return hit[1]

    matches = await _search(client, location, 1)
    if not matches:
        raise LookupError("No place found for that location")
    spots = await _search(client, f"top attractions in {location}", attractions) if attractions else []

    result = {"place": matches[0], "attractions": spots}
    _cache[cache_key] = (monotonic() + CACHE_TTL_SECONDS, result)
    return result

async def get_place_details(client: httpx.AsyncClient, place_id: str):
    cache_key = f"detail:{place_id}"
    hit = _cache.get(cache_key)
    if hit and hit[0] > monotonic():
        return hit[1]

    try:
        resp = await client.get(f"{BASE_URL}/places/{place_id}", headers=_headers(DETAIL_FIELDS))
    except httpx.RequestError as exc:
        logger.error(f"Places request failed: {type(exc).__name__}")
        raise

    raw = _check(resp)
    detail = {
        **_trim(raw),
        "website": raw.get("websiteUri"),
        "phone": raw.get("nationalPhoneNumber"),
        "hours": (raw.get("regularOpeningHours") or {}).get("weekdayDescriptions", []),
    }
    _cache[cache_key] = (monotonic() + CACHE_TTL_SECONDS, detail)
    return detail
