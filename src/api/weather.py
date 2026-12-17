import httpx
from datetime import date
from src.settings import get_settings
from logging import getLogger

logger = getLogger(__name__)

# lazy load settings
settings = get_settings()
base_url = settings.xweather_url

# xweather needs the credentials as query params for requests :o
def _auth_params() -> dict[str, str]:
    return {
        "client_id": settings.xweather_id.get_secret_value(),
        "client_secret": settings.xweather_secret.get_secret_value(),
    }

# daily forecast structure from xweather: /forecasts/dallas,tx?limit=10
# {
#   'success': true,
#   'error': null,
#   'response': {
#       'periods': [10 day forecast data]   
#   }
# }
# period structure
#  {timestamp, dateTimeISO, maxTempC/F, minTempC/F, avgTempC/F, avgFeelsLikeC/F,}
#   maxDewPointC/F, avgDewpointC/F, max/minHumidity, humidity, snowIN/CM,
#   windspeedKPH/MPH, weather, icon, visibilityKM/MI, sunriseISO, sunsetISO}

async def get_weather_forecast(
        client: httpx.AsyncClient, 
        location: str, start: date, end: date
) -> dict:
    params = {"from": start.isoformat(), "to": end.isoformat(), **_auth_params()}
    try:
        resp = await client.get(f"{base_url}/forecasts/{location}", params=params)
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        logger.error(f"Forecast request failed. Status: {exc.response.status_code}")
        raise
    except httpx.RequestError as exc:
        logger.error(f"Forecast request failed: {type(exc).__name__}")
        raise

    body = resp.json()
    if not body.get("success"):
        error = body.get("error") or {}
        raise ValueError(error.get("description", "Unknown weather API error"))

    return body["response"][0]

# fetch current conditions for specified city
async def get_day_weather(
        client: httpx.AsyncClient,
        location: str
) -> dict:
    try:
        resp = await client.get(f"{base_url}/conditions/{location}", params=_auth_params())
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        logger.error(f"Conditions request failed. Status: {exc.response.status_code}")
        raise
    except httpx.RequestError as exc:
        logger.error(f"Conditions request failed: {type(exc).__name__}")
        raise

    body = resp.json()
    if not body.get("success"):
        error = body.get("error") or {}
        raise ValueError(error.get("description", "Unknown weather API error"))

    return body["response"][0]

async def get_weather_conditions(
    client: httpx.AsyncClient,
    location: str,
    _from: date,
    _to: date,
    interval_hours: int = 24
) -> dict:
    # TODO: implement to get PAST weather conditions for some given range and a location!
    params = {
        "psort": "dt",
        "from": _from.isoformat(),
        "to": _to.isoformat(),
        "filter": f"{interval_hours}hr",
        **_auth_params(),
    }
    try:
        resp = await client.get(f"{base_url}/conditions/{location}", params=params)
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        logger.error(f"Conditions request failed. Status: {exc.response.status_code}")
        raise
    except httpx.RequestError as exc:
        logger.error(f"Conditions request failed: {type(exc).__name__}")
        raise

    body = resp.json()
    if not body.get("success"):
        error = body.get("error") or {}
        raise ValueError(error.get("description", "Unknown weather API error"))

    return body["response"][0]