import asyncpg
import httpx
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request
from src.db.psqldb import get_conn
from src.api.weather import get_weather_conditions
from src.types.scheme import QueryCreate
from asyncpg.protocol import Record

def get_http(req: Request) -> httpx.AsyncClient:
    return req.app.state.http

db_router = APIRouter(
    prefix="/api/queries",
    tags=["queries"]
)

@db_router.post("", status_code=201)
async def create_query(
    body: QueryCreate,
    conn: asyncpg.Connection = Depends(get_conn),
    client: httpx.AsyncClient = Depends(get_http)
):
    try:
        data = await get_weather_conditions(
            client, body.location, body.start_date, body.end_date, body.interval_hours
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Weather provider unavailable")

    query = None
    place = data["place"]
    loc = data["loc"]
    readings = [
        (
            datetime.fromisoformat(p["dateTimeISO"]),
            p.get("tempF"),
            p.get("feelslikeF"),
            p.get("humidity"),
            p.get("windSpeedMPH"),
            p.get("windDir"),
            p.get("weather"),
        )
        for p in data["periods"]
    ]

    async with conn.transaction():
        location_id = await conn.fetchval(
            """
            INSERT INTO locations (name, state, country, lat, long, tz)
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (lat, long) DO UPDATE SET name = EXCLUDED.name
            RETURNING id
            """,
            place["name"], place.get("state"), place["country"],
            loc["lat"], loc["long"], data["profile"]["tz"],
        )
        query: asyncpg.Record | None = await conn.fetchrow(
            """
            INSERT INTO queries (location_id, search_text, start_date, end_date, interval_hours, note)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING *
            """,
            location_id, body.location, body.start_date, body.end_date,
            body.interval_hours, body.note,
        )

        if query is None:
            raise HTTPException(
                status_code=500,
                detail="Failed to create query"
            )
        
        await conn.executemany(
            """
            INSERT INTO readings
                (query_id, date_time, temp_f, feels_like_f, humidity, wind_speed_mph, wind_dir, weather)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            """,
            [(query["id"], *r) for r in readings],
        )

    return {
        **dict(query),
        "place": {
            "name": place["name"],
            "state": place.get("state"),
            "country": place["country"],
            "lat": loc["lat"],
            "long": loc["long"],
            "tz": data["profile"]["tz"],
        },
        "readings": [
            {
                "time": r[0], "temp_f": r[1], "feels_like_f": r[2], "humidity": r[3],
                "wind_speed_mph": r[4], "wind_dir": r[5], "weather": r[6],
            }
            for r in readings
        ],
    }

@db_router.get("/saved")
async def get_saved_queries(
    conn: asyncpg.Connection = Depends(get_conn)
):
    # TODO: implement such that it returns all saved queries
    pass


@db_router.get("/saved/{id}")
async def get_query_by_id():
    # TODO: implement search by unique query id
    pass