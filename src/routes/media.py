import httpx
from urllib.parse import quote_plus
from fastapi import APIRouter, HTTPException, Path, Query, Request
from src.settings import get_settings
from src.api.youtube import get_location_videos
from src.api.locations import get_location_places, get_place_details

media_router = APIRouter(
    prefix="/api/media",
    tags=["media"]
)

@media_router.get("/map")
async def get_map(location: str = Query(min_length=1, max_length=100)):
    location = location.strip()
    q = quote_plus(location)
    key = get_settings().google_maps_key.get_secret_value()
    return {
        "location": location,
        "embed_url": f"https://www.google.com/maps/embed/v1/search?key={key}&q={q}",
        "maps_link": f"https://www.google.com/maps/search/?api=1&query={q}",
    }

@media_router.get("/places")
async def get_places(
    request: Request,
    location: str = Query(min_length=1, max_length=100),
    attractions: int = Query(default=5, ge=0, le=10),
):
    try:
        return await get_location_places(request.app.state.http, location.strip(), attractions)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Places provider unavailable")

@media_router.get("/places/{place_id}")
async def get_place(request: Request, place_id: str = Path(pattern=r"^[A-Za-z0-9_-]{10,200}$")):
    try:
        return await get_place_details(request.app.state.http, place_id)
    except ValueError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Places provider unavailable")

@media_router.get("/videos")
async def get_videos(
    request: Request,
    location: str = Query(min_length=1, max_length=100),
    limit: int = Query(default=5, ge=1, le=10),
):
    try:
        videos = await get_location_videos(request.app.state.http, location, limit)
    except ValueError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Video provider unavailable")
    return {"location": location.strip(), "videos": videos}
