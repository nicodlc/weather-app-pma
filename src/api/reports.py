import csv
import io
import json
from abc import ABC, abstractmethod
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

# just choosing CSV and JSON to simplify exports on data. 
# image might be a little too bloated with external dependencies
# so parsing to markdown might not be the greatest move.

CSV_COLUMNS = [
    "query_id", "search_text", "location", "state", "country", "lat", "long", "tz",
    "start_date", "end_date", "interval_hours", "note", "created_at",
    "reading_time", "temp_f", "feels_like_f", "humidity", "wind_speed_mph", "wind_dir", "weather",
]

def _json_default(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (UUID, Decimal)):
        return str(value) if isinstance(value, UUID) else float(value)
    raise TypeError(f"Cannot serialize {type(value).__name__}")

# export decision comes from user so a generalized pattern comes in handy :D
class Exporter(ABC):
    media_type: str
    extension: str

    @abstractmethod
    def render(self, queries: list[dict]) -> str: ...

class JsonExporter(Exporter):
    media_type = "application/json"
    extension = "json"

    def render(self, queries: list[dict]) -> str:
        return json.dumps({"status": 200, "data": queries}, default=_json_default, indent=2)

class CsvExporter(Exporter):
    media_type = "text/csv"
    extension = "csv"

    def render(self, queries: list[dict]) -> str:
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for q in queries:
            base = {
                "query_id": q["id"],
                "search_text": q["search_text"],
                "location": q["place"]["name"],
                "state": q["place"]["state"],
                "country": q["place"]["country"],
                "lat": q["place"]["lat"],
                "long": q["place"]["long"],
                "tz": q["place"]["tz"],
                "start_date": q["start_date"],
                "end_date": q["end_date"],
                "interval_hours": q["interval_hours"],
                "note": q["note"],
                "created_at": q["created_at"],
            }
            for r in q["readings"]:
                writer.writerow({
                    **base,
                    "reading_time": r["date_time"],
                    "temp_f": r["temp_f"],
                    "feels_like_f": r["feels_like_f"],
                    "humidity": r["humidity"],
                    "wind_speed_mph": r["wind_speed_mph"],
                    "wind_dir": r["wind_dir"],
                    "weather": r["weather"],
                })
        return buffer.getvalue()

EXPORTERS: dict[str, Exporter] = {
    "json": JsonExporter(),
    "csv": CsvExporter(),
}

def get_exporter(fmt: str) -> Exporter:
    try:
        return EXPORTERS[fmt.lower()]
    except KeyError:
        raise ValueError(f"Unsupported export format: {fmt}. Available: {', '.join(EXPORTERS)}")
