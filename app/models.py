from datetime import datetime
from pydantic import BaseModel, Field


class SkyRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    datetime: datetime
    minimum_altitude: float = Field(default=0, ge=-90, le=90)


class VisibleObject(BaseModel):
    name: str
    category: str
    altitude_degrees: float
    azimuth_degrees: float


class SkyResponse(BaseModel):
    observer_latitude: float
    observer_longitude: float
    observation_time_utc: datetime
    visible_objects: list[VisibleObject]
    image_path: str



class SpaceQuestionRequest(BaseModel):
    question: str = Field(
        min_length=3,
        max_length=1500,
        description=(
            "A question related to space, astronomy or spaceflight."
        ),
    )
    search_web: bool = Field(
        default=True,
        description=(
            "Use Gemini Google Search grounding for a current, cited answer."
        ),
    )
    include_videos: bool = Field(
        default=True,
        description=(
            "Include relevant YouTube videos or a YouTube discovery link."
        ),
    )

