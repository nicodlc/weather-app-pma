from dataclasses import dataclass
from datetime import date, datetime
from typing import Generic, TypeVar
from uuid import UUID

from pydantic import AliasChoices, BaseModel, Field

D = TypeVar("D")


class Place(BaseModel):
    name: str
    state: str | None = None
    country: str
    lat: float
    long: float
    tz: str


class Reading(BaseModel):
    time: datetime = Field(validation_alias=AliasChoices("time", "date_time"))
    temp_f: float | None = None
    feels_like_f: float | None = None
    humidity: float | None = None
    wind_speed_mph: float | None = None
    wind_dir: str | None = None
    weather: str | None = None


class RecentSearch(BaseModel):
    id: UUID
    location: str
    start_date: date
    end_date: date
    interval_hours: int
    fetched_at: datetime
    saved_query_id: UUID | None = None
    place: Place


class SearchResult(RecentSearch):
    cached: bool = False
    readings: list[Reading] = Field(default_factory=list)


class SavedSummary(BaseModel):
    id: UUID
    search_text: str
    start_date: date
    end_date: date
    interval_hours: int
    note: str | None = None
    created_at: datetime
    location_name: str
    state: str | None = None
    country: str
    reading_count: int


class SavedDetail(BaseModel):
    id: UUID
    search_text: str
    start_date: date
    end_date: date
    interval_hours: int
    note: str | None = None
    created_at: datetime
    updated_at: datetime
    place: Place
    readings: list[Reading] = Field(default_factory=list)


class MapInfo(BaseModel):
    location: str
    embed_url: str
    maps_link: str


class PlaceInfo(BaseModel):
    place_id: str | None = None
    name: str | None = None
    address: str | None = None
    lat: float | None = None
    long: float | None = None
    rating: float | None = None
    rating_count: int | None = None
    types: list[str] = Field(default_factory=list)
    summary: str | None = None
    maps_url: str | None = None


class PlacesResult(BaseModel):
    place: PlaceInfo
    attractions: list[PlaceInfo] = Field(default_factory=list)


class Video(BaseModel):
    video_id: str
    title: str
    channel: str
    thumbnail: str
    url: str


class VideosResult(BaseModel):
    location: str
    videos: list[Video] = Field(default_factory=list)


@dataclass
class Outcome(Generic[D]):
    data: D | None = None
    error: str | None = None


@dataclass
class SearchBundle:
    search: Outcome[SearchResult]
    map: Outcome[MapInfo]
    places: Outcome[PlacesResult]
    videos: Outcome[VideosResult]
