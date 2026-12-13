import requests
from pydantic import Query
from src.settings import get_settings
from src.types import WeatherForecast, WeatherConditions

# lazy load settings
settings = get_settings()
forecast_url = f"{settings.weather_url}/forecasts/"
conditions_url = f"{settings.weather_url}/conditions/"

def get_weather_forecast(city: str, n_days: int):
    #TODO: Implementation pending
    pass

def get_weather_conditions(city: str, n_hours: int):
    #TODO: implement it here
    pass
