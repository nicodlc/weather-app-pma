from pydantic import BaseModel, Field
from typing import Tuple, Dict

class WeatherDay(BaseModel):
    date: str = Field(description="Date of the measurement")
    temp: Dict[str, float] = Field("Avg, min, max, night, morning")
    pressure: float = Field()
    sun: Tuple[str, str] = Field("Sunrise, Sunset")
    details: Dict[str, float] = Field()

