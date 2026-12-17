from fastapi import FastAPI
from contextlib import asynccontextmanager
from src.settings import get_settings
from httpx import AsyncClient

# db imports
from src.db.psqldb import psql_connect, psql_close
from src.routes.db_manage import db_router, searches_router
from src.cache import RecentSearches

# other imports
from src.routes.weather_manage import weather_router
from src.routes.media import media_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.pool = await psql_connect(settings.db_url.get_secret_value())
    app.state.http = AsyncClient()
    app.state.recent = RecentSearches()
    yield
    await psql_close(app.state.pool)
    await app.state.http.aclose()

app = FastAPI(
    title="Weather App, but its internals",
    description="Models interactions with DB and other external APIs",
    lifespan=lifespan
)

@app.get("/")
def root():
    return {
        "message": "running!"
    }

app.include_router(db_router)
app.include_router(searches_router)
app.include_router(weather_router)
app.include_router(media_router)