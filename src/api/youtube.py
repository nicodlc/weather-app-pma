import html
import httpx
from time import monotonic
from logging import getLogger
from src.settings import get_settings

logger = getLogger(__name__)

SEARCH_URL = "https://youtube.googleapis.com/youtube/v3/search"
CACHE_TTL_SECONDS = 6 * 60 * 60

_cache: dict[str, tuple[float, list[dict]]] = {}

async def get_location_videos(
    client: httpx.AsyncClient, location: str, max_results: int = 5
) -> list[dict]:
    cache_key = f"{location.strip().lower()}:{max_results}"
    hit = _cache.get(cache_key)
    if hit and hit[0] > monotonic():
        return hit[1]

    params = {
        "part": "snippet",
        "type": "video",
        "maxResults": max_results,
        "q": f"{location} travel",
        "key": get_settings().youtube_api_key.get_secret_value(),
    }
    try:
        resp = await client.get(SEARCH_URL, params=params)
    except httpx.RequestError as exc:
        logger.error(f"YouTube request failed: {type(exc).__name__}")
        raise

    if resp.status_code != 200:
        error = resp.json().get("error", {}) if resp.content else {}
        reason = (error.get("errors") or [{}])[0].get("reason", "unknown")
        logger.error(f"YouTube request failed. Status: {resp.status_code}, reason: {reason}")
        raise ValueError(f"YouTube error: {reason}")

    videos = [
        {
            "video_id": item["id"]["videoId"],
            "title": html.unescape(item["snippet"]["title"]),
            "channel": html.unescape(item["snippet"]["channelTitle"]),
            "thumbnail": item["snippet"]["thumbnails"]["medium"]["url"],
            "url": f"https://www.youtube.com/watch?v={item['id']['videoId']}",
        }
        for item in resp.json().get("items", [])
    ]
    _cache[cache_key] = (monotonic() + CACHE_TTL_SECONDS, videos)
    return videos
