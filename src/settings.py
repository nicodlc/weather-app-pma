from pydantic import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr
from functools import lru_cache

# main idea: loads once at startup
# then use as object to retrieve from .env
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    db_url: SecretStr 
    weather_url: str = Field()
    weather_id: str = Field()
    weather_secret: SecretStr

@lru_cache
def get_settings() -> Settings:
    return Settings()