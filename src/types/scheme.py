from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Tuple, Dict, Any
from datetime import datetime, date

class WeatherDay(BaseModel):
    time: datetime
    temp: Dict[str, Any]
    feels_like: float | None
    humidity: float | None
    weather: str 
    wind: Dict[str, Any]
    
class QuerySearch(BaseModel):
    location: str 
    start_date: date
    end_date: date
    interval_hours: int = Field(default=24, ge=1, le=24, description="Data per interval in hours")

    @field_validator("location")
    @classmethod
    def location_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("location cannot be blank")
        return v

    @model_validator(mode="after")
    def check_range(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        if (self.end_date - self.start_date).days > 31:
            raise ValueError("date range cannot exceed 31 days")
        return self

class QueryCreate(QuerySearch):
    note: str | None = Field(default=None, max_length=500)

class SaveSearch(BaseModel):
    note: str | None = Field(default=None, max_length=500)

class QueryUpdate(BaseModel):
    note: str | None = Field(default=None, max_length=500, description="Editable, does not issue a re-fetch on data")
    location: str | None = Field(default=None, description="This one issues a re-fetch on data!!")

    @field_validator("location")
    @classmethod
    def location_not_blank(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if not v:
            raise ValueError("location cannot be blank")
        return v

class ReadingUpdate(BaseModel):
    temp_f: float | None = Field(default=None, ge=-130, le=140) # does not issue a re-fetch
    feels_like_f: float | None = Field(default=None, ge=-180, le=180)
    humidity: int | None = Field(default=None, ge=0, le=100) # does not issue a re-fetch 
    wind_speed_mph: float | None = Field(default=None, ge=0, le=250)
    wind_dir: str | None = Field(default=None, max_length=3)
    weather: str | None = Field(default=None, max_length=100) # does not issue a re-fetch
