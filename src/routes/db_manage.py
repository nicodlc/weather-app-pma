import asyncpg
import httpx
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from src.db.psqldb import get_conn
from src.api.weather import get_weather_conditions
from src.types.scheme import QueryCreate, QuerySearch, QueryUpdate, ReadingUpdate, SaveSearch
from src.cache import RecentSearches
from src.db.queries import store_query, place_from, readings_from, reading_dicts, fetch_saved_for_export
from src.api.reports import get_exporter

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

    return await store_query(
        conn, body.location, body.start_date, body.end_date,
        body.interval_hours, body.note, data,
    )

searches_router = APIRouter(
    prefix="/api/searches",
    tags=["searches"]
)

def get_recent(req: Request) -> RecentSearches:
    return req.app.state.recent

def _summary(item) -> dict:
    return {
        "id": item.id,
        "location": item.location,
        "start_date": item.start_date,
        "end_date": item.end_date,
        "interval_hours": item.interval_hours,
        "fetched_at": item.fetched_at,
        "saved_query_id": item.saved_query_id,
        "place": place_from(item.data),
    }

@searches_router.post("")
async def run_search(
    body: QuerySearch,
    client: httpx.AsyncClient = Depends(get_http),
    recent: RecentSearches = Depends(get_recent)
):
    item = recent.find(body.location, body.start_date, body.end_date, body.interval_hours)
    cached = item is not None

    if item is None:
        try:
            data = await get_weather_conditions(
                client, body.location, body.start_date, body.end_date, body.interval_hours
            )
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
        except httpx.HTTPError:
            raise HTTPException(status_code=502, detail="Weather provider unavailable")
        item = recent.add(body.location, body.start_date, body.end_date, body.interval_hours, data)

    return {
        **_summary(item),
        "cached": cached,
        "readings": reading_dicts(readings_from(item.data)),
    }

@searches_router.get("")
async def list_recent(recent: RecentSearches = Depends(get_recent)):
    return [_summary(i) for i in recent.recent()]

@searches_router.post("/{search_id}/save", status_code=201)
async def save_search(
    search_id: UUID,
    body: SaveSearch,
    conn: asyncpg.Connection = Depends(get_conn),
    recent: RecentSearches = Depends(get_recent)
):
    item = recent.get(search_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Search not found or expired")
    if item.saved_query_id is not None:
        raise HTTPException(status_code=409, detail="Search already saved")

    stored = await store_query(
        conn, item.location, item.start_date, item.end_date,
        item.interval_hours, body.note, item.data,
    )
    item.saved_query_id = stored["id"]
    return stored

@db_router.get("/saved")
async def get_saved_queries(
    location: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    conn: asyncpg.Connection = Depends(get_conn)
):
    rows = await conn.fetch(
        """
        SELECT
            q.id,
            q.search_text,
            q.start_date,
            q.end_date,
            q.interval_hours,
            q.note,
            q.created_at,
            l.name AS location_name,
            l.state,
            l.country,
            count(r.id) AS reading_count
        FROM queries AS q
        JOIN locations AS l ON q.location_id = l.id
        LEFT JOIN readings AS r ON r.query_id = q.id
        WHERE ($1::text IS NULL
               OR l.name ILIKE '%' || $1 || '%'
               OR q.search_text ILIKE '%' || $1 || '%')
        GROUP BY q.id, l.id
        ORDER BY q.created_at DESC
        LIMIT $2 OFFSET $3
        """,
        location, limit, offset
    )
    return [dict(r) for r in rows]


@db_router.get("/export")
async def export_saved_queries(
    format: str = Query(default="json"),
    conn: asyncpg.Connection = Depends(get_conn)
):
    try:
        exporter = get_exporter(format)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    queries = await fetch_saved_for_export(conn)
    return Response(
        content=exporter.render(queries),
        media_type=exporter.media_type,
        headers={"Content-Disposition": f'attachment; filename="weather_export.{exporter.extension}"'},
    )

@db_router.get("/saved/{query_id}")
async def get_query_by_id(
    query_id: UUID,
    conn: asyncpg.Connection = Depends(get_conn) 
):
    query = await conn.fetchrow(
        """
        SELECT q.*, l.name, l.state, l.country, l.lat, l.long, l.tz
        FROM queries AS q
        JOIN locations AS l ON q.location_id = l.id
        WHERE q.id = $1
        """,
        query_id
    )
    if query is None:
        raise HTTPException(status_code=404, detail="Query not found")

    readings = await conn.fetch(
        """
        SELECT date_time, temp_f, feels_like_f, humidity, wind_speed_mph, wind_dir, weather
        FROM readings
        WHERE query_id = $1
        ORDER BY date_time
        """,
        query_id
    )

    result = dict(query)
    place = {k: result.pop(k) for k in ("name", "state", "country", "lat", "long", "tz")}
    return {**result, "place": place, "readings": [dict(r) for r in readings]}

@db_router.patch("/{query_id}")
async def update_query(
    query_id: UUID,
    body: QueryUpdate,
    conn: asyncpg.Connection = Depends(get_conn),
    client: httpx.AsyncClient = Depends(get_http)
):
    changes = body.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(status_code=400, detail="No fields provided to update")

    if "location" in changes and changes["location"] is None:
        raise HTTPException( status_code=422, detail="Location cannot be null!")

    data = await conn.fetchrow(
        "SELECT * FROM queries WHERE id = $1",
        query_id
    )

    if data is None:
        raise HTTPException( status_code=404, detail="Query not found!")

    if "location" not in changes:
        updated = await conn.fetchrow(
            """
                UPDATE queries
                SET note = $1, updated_at = now()
                WHERE id = $2
                RETURNING *
            """,
            body.note,
            query_id
        )

        if updated is None:
            raise HTTPException(404, "Query not found")

        return dict(updated)

    locc = body.location 

    if locc is None:
        raise HTTPException(status_code=422,detail="Location cannot be null")

    try:
        # changing the location issues a data re-fetch if the user proceeds to do so
        new_data = await get_weather_conditions(
            client, 
            locc,
            data["start_date"],
            data["end_date"],
            interval_hours=data["interval_hours"]
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except httpx.HTTPError:
        raise HTTPException(status_code=502,detail="Weather provider unavailable")

    place = new_data["place"]
    loc = new_data["loc"]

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
        for p in new_data["periods"]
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
            loc["lat"], loc["long"], new_data["profile"]["tz"],
        )
        updated: asyncpg.Record | None = await conn.fetchrow(
            """
            UPDATE queries
            SET location_id = $1, search_text = $2, note = $3, updated_at = now()
            WHERE id = $4
            RETURNING *
            """,
            location_id, body.location, changes.get("note", data["note"]), query_id
        )
        await conn.execute("DELETE FROM readings WHERE query_id = $1", query_id)
        await conn.executemany(
            """
            INSERT INTO readings
                (query_id, date_time, temp_f, feels_like_f, humidity, wind_speed_mph, wind_dir, weather)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            """,
            [(query_id, *r) for r in readings],
        )

    if updated is None:
        raise HTTPException(status_code=404, detail="Error")

    return {
        **dict(updated),
        "place": {
            "name": place["name"],
            "state": place.get("state"),
            "country": place["country"],
            "lat": loc["lat"],
            "long": loc["long"],
            "tz": new_data["profile"]["tz"],
        },
        "readings": [
            {
                "time": r[0], "temp_f": r[1], "feels_like_f": r[2], "humidity": r[3],
                "wind_speed_mph": r[4], "wind_dir": r[5], "weather": r[6],
            }
            for r in readings
        ],
    }

READING_COLUMNS = {"temp_f", "feels_like_f", "humidity", "wind_speed_mph", "wind_dir", "weather"}

@db_router.patch("/{query_id}/readings/{reading_id}")
async def update_reading(
    query_id: UUID,
    reading_id: UUID,
    body: ReadingUpdate,
    conn: asyncpg.Connection = Depends(get_conn)
):
    changes = {k: v for k, v in body.model_dump(exclude_unset=True).items() if k in READING_COLUMNS}

    if not changes:
        raise HTTPException(status_code=400, detail="No fields provided to update")

    set_clause = ", ".join(f"{col} = ${i}" for i, col in enumerate(changes, start=1))
    n = len(changes)

    async with conn.transaction():
        row = await conn.fetchrow(
            f"""
            UPDATE readings
            SET {set_clause}
            WHERE id = ${n + 1} AND query_id = ${n + 2}
            RETURNING date_time, temp_f, feels_like_f, humidity, wind_speed_mph, wind_dir, weather
            """,
            *changes.values(), reading_id, query_id
        )
        if row is None:
            raise HTTPException(status_code=404, detail="Reading not found")
        await conn.execute("UPDATE queries SET updated_at = now() WHERE id = $1", query_id)

    return dict(row)

@db_router.delete("/{query_id}", status_code=204)
async def delete_query(
    query_id: UUID,
    conn: asyncpg.Connection = Depends(get_conn)
):
    _del = await conn.fetchval(
        """
        DELETE FROM queries
        WHERE id = $1
        RETURNING id
        """,
        query_id
    )

    if _del is None:
        raise HTTPException(status_code=404, detail="Item not found, nothing deleted")

    return Response(status_code=204)