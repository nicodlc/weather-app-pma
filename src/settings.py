from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr
from functools import lru_cache

# main idea: loads once at startup
# then use as object to retrieve from .env
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    db_url: SecretStr 
    xweather_url: str= Field(description="Weather API URL")
    xweather_id: SecretStr
    xweather_secret: SecretStr
    google_maps_key: SecretStr
    youtube_api_key: SecretStr
    places_api_key: SecretStr

@lru_cache
def get_settings() -> Settings:
    return Settings()