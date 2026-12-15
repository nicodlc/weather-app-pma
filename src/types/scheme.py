from pydantic import BaseModel, Field
from typing import Tuple, Dict

class WeatherDay(BaseModel):
    date: str = Field(description="Datetime ISO")
    temp: Dict[str, float] = Field("Avg, min, max, night, morning")
    feels_like: Dict[str, float] = Field(description="Avg, min, max, current")
    pressure: float = Field()
    sun: Tuple[str, str] = Field("Sunrise, Sunset")
    details: Dict[str, float] = Field()

