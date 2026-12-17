import asyncpg
from datetime import date, datetime

def place_from(data: dict) -> dict:
    return {
        "name": data["place"]["name"],
        "state": data["place"].get("state"),
        "country": data["place"]["country"],
        "lat": data["loc"]["lat"],
        "long": data["loc"]["long"],
        "tz": data["profile"]["tz"],
    }

def readings_from(data: dict) -> list[tuple]:
    return [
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

def reading_dicts(readings: list[tuple]) -> list[dict]:
    return [
        {
            "time": r[0], "temp_f": r[1], "feels_like_f": r[2], "humidity": r[3],
            "wind_speed_mph": r[4], "wind_dir": r[5], "weather": r[6],
        }
        for r in readings
    ]

async def store_query(
    conn: asyncpg.Connection,
    search_text: str,
    start_date: date,
    end_date: date,
    interval_hours: int,
    note: str | None,
    data: dict,
) -> dict:
    place = place_from(data)
    readings = readings_from(data)

    async with conn.transaction():
        location_id = await conn.fetchval(
            """
            INSERT INTO locations (name, state, country, lat, long, tz)
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (lat, long) DO UPDATE SET name = EXCLUDED.name
            RETURNING id
            """,
            place["name"], place["state"], place["country"],
            place["lat"], place["long"], place["tz"],
        )
        query = await conn.fetchrow(
            """
            INSERT INTO queries (location_id, search_text, start_date, end_date, interval_hours, note)
            VALUES ($1, $2, $3, $4, $5, $6)
            RETURNING *
            """,
            location_id, search_text, start_date, end_date, interval_hours, note,
        )
        if query is None:
            raise RuntimeError("Insert into queries returned no row")
        await conn.executemany(
            """
            INSERT INTO readings
                (query_id, date_time, temp_f, feels_like_f, humidity, wind_speed_mph, wind_dir, weather)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            """,
            [(query["id"], *r) for r in readings],
        )

    return {**dict(query), "place": place, "readings": reading_dicts(readings)}
