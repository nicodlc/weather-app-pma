from fastapi import APIRouter, Depends
from src.api.weather import get_weather_forecast, get_day_weather

weather_router = APIRouter(
    prefix="/api/weather/"
)

@weather_router.get("/current")
async def get_current_weather():
    # TODO: bind this to weather.get_weather_forecast
    try:
        today = get_day_weather()
    except Exception as e:
        raise e
    # TODO: parse response, return relevant fields (on the file!)
    pass

@weather_router.get("/forecast")
async def get_forecast_weather():
    # TODO: bind this to weather.get_weather_forecast 
    # TODO: parse response, return relevant fields (on the file!)
    pass
