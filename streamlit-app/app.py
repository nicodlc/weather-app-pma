import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta, timezone
from typing import Any, TypeVar
from uuid import UUID

import httpx
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from pydantic import BaseModel

from models import (
    MapInfo,
    Outcome,
    PlaceInfo,
    PlacesResult,
    Reading,
    RecentSearch,
    SavedDetail,
    SavedSummary,
    SearchBundle,
    SearchResult,
    VideosResult,
)

API_URL = os.getenv("API_URL", "http://localhost:8080")
M = TypeVar("M", bound=BaseModel)

COLUMN_LABELS = {
    "time": "time",
    "temp_f": "temp (F)",
    "feels_like_f": "feels like (F)",
    "humidity": "humidity (%)",
    "wind_speed_mph": "wind (mph)",
    "wind_dir": "wind dir",
    "weather": "weather",
}

st.set_page_config(page_title="Weather App", layout="wide")


@st.cache_resource
def get_client() -> httpx.Client:
    return httpx.Client(base_url=API_URL, timeout=30)


def error_detail(resp: httpx.Response) -> str:
    try:
        body = resp.json()
    except ValueError:
        return resp.text or f"HTTP {resp.status_code}"
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, list):
        return "; ".join(str(d.get("msg", d)) if isinstance(d, dict) else str(d) for d in detail)
    return str(detail) if detail else f"HTTP {resp.status_code}"


def send(
    client: httpx.Client, method: str, path: str, **kwargs: Any
) -> tuple[httpx.Response | None, str | None]:
    try:
        resp = client.request(method, path, **kwargs)
    except httpx.HTTPError as exc:
        return None, f"Request failed: {type(exc).__name__}"
    if resp.is_error:
        return None, error_detail(resp)
    return resp, None


def fetch(client: httpx.Client, model: type[M], method: str, path: str, **kwargs: Any) -> Outcome[M]:
    resp, err = send(client, method, path, **kwargs)
    if resp is None:
        return Outcome(error=err)
    try:
        return Outcome(data=model.model_validate(resp.json()))
    except ValueError as exc:
        return Outcome(error=f"Unexpected response from {path} ({type(exc).__name__})")


def fetch_list(
    client: httpx.Client, model: type[M], method: str, path: str, **kwargs: Any
) -> Outcome[list[M]]:
    resp, err = send(client, method, path, **kwargs)
    if resp is None:
        return Outcome(error=err)
    try:
        return Outcome(data=[model.model_validate(item) for item in resp.json()])
    except (ValueError, TypeError) as exc:
        return Outcome(error=f"Unexpected response from {path} ({type(exc).__name__})")


def execute(client: httpx.Client, method: str, path: str, **kwargs: Any) -> str | None:
    _, err = send(client, method, path, **kwargs)
    return err


def fetch_export(client: httpx.Client, fmt: str) -> bytes | None:
    resp, _ = send(client, "GET", "/api/queries/export", params={"format": fmt})
    return resp.content if resp is not None else None


def saved_ids() -> set[UUID]:
    if "saved_ids" not in st.session_state:
        st.session_state["saved_ids"] = set()
    ids: set[UUID] = st.session_state["saved_ids"]
    return ids


def as_date(value: object, fallback: date) -> date:
    return value if isinstance(value, date) else fallback


def show(value: float | None, unit: str = "") -> str:
    return "n/a" if value is None else f"{value:g}{unit}"


def readings_frame(readings: list[Reading]) -> pd.DataFrame:
    df = pd.DataFrame([r.model_dump() for r in readings], columns=list(Reading.model_fields))
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df.rename(columns=COLUMN_LABELS)


def run_search(client: httpx.Client, location: str, start: date, end: date, interval: int) -> SearchBundle:
    body = {
        "location": location,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "interval_hours": interval,
    }
    with ThreadPoolExecutor(max_workers=4) as pool:
        search = pool.submit(fetch, client, SearchResult, "POST", "/api/searches", json=body)
        map_info = pool.submit(fetch, client, MapInfo, "GET", "/api/media/map", params={"location": location})
        places = pool.submit(
            fetch, client, PlacesResult, "GET", "/api/media/places",
            params={"location": location, "attractions": 5},
        )
        videos = pool.submit(
            fetch, client, VideosResult, "GET", "/api/media/videos",
            params={"location": location, "limit": 5},
        )
        return SearchBundle(
            search=search.result(),
            map=map_info.result(),
            places=places.result(),
            videos=videos.result(),
        )


def save_search(client: httpx.Client, search_id: UUID, note: str | None) -> None:
    err = execute(client, "POST", f"/api/searches/{search_id}/save", json={"note": note or None})
    if err:
        st.error(err)
        return
    saved_ids().add(search_id)
    st.success("Saved to the database")


def render_weather(client: httpx.Client, search: SearchResult) -> None:
    place = search.place
    title = place.name.title() + (f", {place.state.upper()}" if place.state else "")
    st.subheader(f"Weather for {title}")
    source = "served from memory" if search.cached else "fetched from Xweather"
    st.caption(
        f"{search.start_date} to {search.end_date} | every {search.interval_hours}h | {source} | tz {place.tz}"
    )
    if not search.readings:
        st.info("No readings returned for this range")
        return

    first = search.readings[0]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Temperature", show(first.temp_f, " F"))
    c2.metric("Feels like", show(first.feels_like_f, " F"))
    c3.metric("Humidity", show(first.humidity, " %"))
    c4.metric("Wind", f"{show(first.wind_speed_mph, ' mph')} {first.wind_dir or ''}".strip())

    df = readings_frame(search.readings)
    st.line_chart(df.set_index("time")[["temp (F)", "feels like (F)"]])
    st.dataframe(df, use_container_width=True, hide_index=True)

    already = search.id in saved_ids() or search.saved_query_id is not None
    note = st.text_input("Note (optional)", key="save_note", max_chars=500, disabled=already)
    if st.button("Saved" if already else "Save to database", disabled=already, type="primary"):
        save_search(client, search.id, note)
        st.rerun()


def render_map(outcome: Outcome[MapInfo]) -> None:
    st.markdown("#### Map")
    info = outcome.data
    if info is None:
        st.error(outcome.error or "Map unavailable")
        return
    components.iframe(info.embed_url, height=360)
    st.link_button("Open in Google Maps", info.maps_link)


def place_line(spot: PlaceInfo) -> str:
    name = spot.name or "Unknown place"
    label = f"[{name}]({spot.maps_url})" if spot.maps_url else name
    if spot.rating is not None:
        count = f" ({spot.rating_count})" if spot.rating_count is not None else ""
        label += f" | {spot.rating:g}{count}"
    return f"- {label}"


def render_places(outcome: Outcome[PlacesResult]) -> None:
    st.markdown("#### Place and attractions")
    result = outcome.data
    if result is None:
        st.error(outcome.error or "Places unavailable")
        return
    st.write(f"**{result.place.name or 'Unknown'}**: {result.place.address or 'no address'}")
    for spot in result.attractions:
        st.markdown(place_line(spot))
        if spot.summary:
            st.caption(spot.summary)


def render_videos(outcome: Outcome[VideosResult]) -> None:
    st.markdown("#### Videos")
    result = outcome.data
    if result is None:
        st.error(outcome.error or "Videos unavailable")
        return
    if not result.videos:
        st.info("No videos found")
        return
    for col, video in zip(st.columns(len(result.videos)), result.videos):
        col.image(video.thumbnail)
        col.markdown(f"[{video.title}]({video.url})")
        col.caption(video.channel)


def tab_search(client: httpx.Client) -> None:
    today = date.today()
    latest = today + timedelta(days=15)
    with st.form("search"):
        location = st.text_input("Location", placeholder="City, zip or postal code, e.g. Austin, TX or 75201")
        c1, c2, c3 = st.columns(3)
        start = as_date(
            c1.date_input("From", value=today - timedelta(days=2), min_value=date(2004, 1, 1), max_value=latest),
            today - timedelta(days=2),
        )
        end = as_date(
            c2.date_input("To", value=today, min_value=date(2004, 1, 1), max_value=latest),
            today,
        )
        interval = c3.selectbox("Interval (hours)", [1, 3, 6, 12, 24], index=4) or 24
        submitted = st.form_submit_button("Search", type="primary")

    if submitted:
        if not location.strip():
            st.error("Enter a location")
        elif end < start:
            st.error("The end date must be on or after the start date")
        elif (end - start).days > 31:
            st.error("The date range cannot exceed 31 days")
        else:
            with st.spinner("Fetching weather, map, places and videos"):
                st.session_state["result"] = run_search(client, location.strip(), start, end, interval)

    result: SearchBundle | None = st.session_state.get("result")
    if result is None:
        return

    search = result.search.data
    if search is None:
        st.error(f"Weather: {result.search.error or 'unavailable'}")
    else:
        render_weather(client, search)

    left, right = st.columns(2)
    with left:
        render_map(result.map)
    with right:
        render_places(result.places)
    render_videos(result.videos)


def tab_recent(client: httpx.Client) -> None:
    outcome = fetch_list(client, RecentSearch, "GET", "/api/searches")
    items = outcome.data
    if items is None:
        st.error(outcome.error or "Recent searches unavailable")
        return
    if not items:
        st.info("No recent searches yet. They are kept in memory and expire after an hour.")
        return
    for item in items:
        saved = item.id in saved_ids() or item.saved_query_id is not None
        c1, c2, c3 = st.columns([4, 3, 1])
        c1.write(f"**{item.location}** ({item.start_date} to {item.end_date}, every {item.interval_hours}h)")
        c2.caption(f"fetched {item.fetched_at.astimezone(timezone.utc):%Y-%m-%d %H:%M} UTC")
        if c3.button("Saved" if saved else "Save", key=f"recent-{item.id}", disabled=saved):
            save_search(client, item.id, None)
            st.rerun()


def tab_saved(client: httpx.Client) -> None:
    outcome = fetch_list(client, SavedSummary, "GET", "/api/queries/saved", params={"limit": 100})
    saved = outcome.data
    if saved is None:
        st.error(outcome.error or "Saved history unavailable")
        return
    if not saved:
        st.info("Nothing saved yet. Save a search to see it here.")
        return

    csv_bytes, json_bytes = fetch_export(client, "csv"), fetch_export(client, "json")
    d1, d2, _ = st.columns([1, 1, 4])
    if csv_bytes is not None:
        d1.download_button("Export CSV", csv_bytes, "weather_export.csv", "text/csv")
    if json_bytes is not None:
        d2.download_button("Export JSON", json_bytes, "weather_export.json", "application/json")

    st.dataframe(
        pd.DataFrame([
            {
                "search": s.search_text,
                "location": s.location_name,
                "from": s.start_date,
                "to": s.end_date,
                "interval (h)": s.interval_hours,
                "readings": s.reading_count,
                "note": s.note,
                "saved at": s.created_at,
            }
            for s in saved
        ]),
        use_container_width=True,
        hide_index=True,
    )

    labels = {s.id: f"{s.search_text} | {s.start_date} to {s.end_date}" for s in saved}
    chosen = st.selectbox("Open a saved search", list(labels), format_func=lambda i: labels[i])
    if chosen is None:
        return

    detail_outcome = fetch(client, SavedDetail, "GET", f"/api/queries/saved/{chosen}")
    detail = detail_outcome.data
    if detail is None:
        st.error(detail_outcome.error or "Saved search unavailable")
        return

    st.dataframe(readings_frame(detail.readings), use_container_width=True, hide_index=True)

    note = st.text_input("Note", value=detail.note or "", key=f"note-{chosen}", max_chars=500)
    b1, b2, _ = st.columns([1, 1, 4])
    if b1.button("Update note", key=f"update-{chosen}"):
        err = execute(client, "PATCH", f"/api/queries/{chosen}", json={"note": note})
        if err:
            st.error(err)
        else:
            st.success("Note updated")
            st.rerun()
    if b2.button("Delete", key=f"delete-{chosen}"):
        err = execute(client, "DELETE", f"/api/queries/{chosen}")
        if err:
            st.error(err)
        else:
            st.rerun()


api = get_client()
st.title("Weather App")
search_tab, recent_tab, saved_tab = st.tabs(["Search", "Recent searches", "Saved history"])
with search_tab:
    tab_search(api)
with recent_tab:
    tab_recent(api)
with saved_tab:
    tab_saved(api)
