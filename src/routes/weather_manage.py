import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from src.api.weather import get_weather_forecast, get_day_weather, get_weather_conditions
from datetime import date

weather_router = APIRouter(
    prefix="/api/weather"
)

def get_http(request: Request) -> httpx.AsyncClient:
    return request.app.state.http

def _place(data: dict) -> dict:
    return {
        "name": data["place"]["name"],
        "state": data["place"].get("state"),
        "country": data["place"]["country"],
        "lat": data["loc"]["lat"],
        "long": data["loc"]["long"],
        "tz": data["profile"]["tz"],
    }

def _current_fields(period: dict) -> dict:
    return {
        "time": period["dateTimeISO"],
        "temp": period.get("tempF"),
        "feels_like": period.get("feelslikeF"),
        "humidity": period.get("humidity"),
        "pressure_mb": period.get("pressureMB"),
        "wind_speed_kph": period.get("windSpeedKPH"),
        "wind_dir": period.get("windDir"),
        "visibility_km": period.get("visibilityKM"),
        "uvi": period.get("uvi"),
        "weather": period.get("weather"),
        "icon": period.get("icon"),
    }

def _condition_fields(period: dict) -> dict:
    return {
        "time": period.get("dateTimeISO"),
        "temp": period.get("tempF"),
        "feels_like": period.get("avgFeelslikeF"),
        "humidity": period.get("humidity"),
        "weather": period.get("weather"),
        "wind": {
            "speed": period.get("windSpeedMPH"),
            "direction": period.get("windDir")
        }
    }

def _forecast_fields(period: dict) -> dict:
    return {
        "time": period["dateTimeISO"],
        "max_temp": period.get("maxTempF"),
        "min_temp": period.get("minTempF"),
        "avg_temp": period.get("avgTempF"),
        "avg_feels_like": period.get("avgFeelslikeF"),
        "humidity": period.get("humidity"),
        "pop": period.get("pop"),
        "precip_in": period.get("precipIN"),
        "wind_speed_mph": period.get("windSpeedMPH"),
        "wind_dir": period.get("windDir"),
        "uvi": period.get("uvi"),
        "weather": period.get("weather"),
        "icon": period.get("icon"),
        "sunrise": period.get("sunriseISO") or None,
        "sunset": period.get("sunsetISO") or None,
    }

@weather_router.get("/current")
async def get_current_weather(
    location: str, client: httpx.AsyncClient = Depends(get_http)
):
    try:
        today = await get_day_weather(client, location)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Weather provider unavailable")
    return {
        "place": _place(today),
        "current": _current_fields(today["periods"][0]),
    }

@weather_router.get("/forecast")
async def get_forecast_weather(
    location: str, start: date, end: date, client: httpx.AsyncClient = Depends(get_http)
):
    if end < start:
        raise HTTPException(status_code=422, detail="end must be on or after start")
    try:
        resp = await get_weather_forecast(client, location, start, end)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Weather provider unavailable")
    return {
        "place": _place(resp),
        "periods": [_forecast_fields(p) for p in resp["periods"]],
    }


@weather_router.get("/conditions")
async def get_past_conditions(
    location: str,
    _from: date = Query(alias="from"),
    _to: date = Query(alias="to"),
    interval_hours: int = Query(default=24, ge=1, le=24),
    client: httpx.AsyncClient = Depends(get_http),
):
    # TODO: implement to get PAST weather conditions for some given range and a location!
    if _to < _from:
        raise HTTPException(status_code=422, detail="start date must be on or before end date")
    if (_to - _from).days > 31:
        raise HTTPException(status_code=422, detail="date range cannot exceed 31 days")
    try:
        resp = await get_weather_conditions(client, location, _from, _to, interval_hours)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Weather provider unavailable")
    return {
        "place": _place(resp),
        "periods": [_condition_fields(p) for p in resp["periods"]],
    }
