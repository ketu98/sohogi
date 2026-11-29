"""JSON API for live astronomy: planet positions, the Moon, stars, the local sky and asteroids."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app import core
from app.config import OUTPUT_DIR
from app.core import parse_datetime
from app.models import SkyRequest, SkyResponse, VisibleObject
from app.sky_engine import generate_sky_chart

router = APIRouter(tags=["sky"])

# Objects shown in the Command Center's tracking panel.
TRACKED_OBJECTS = [
    {"id": "iss", "name": "ISS (Zarya)", "category": "space_station", "status": "live-feed-ready",
     "parent": "Earth", "altitude_km": 420, "velocity_km_per_second": 7.66},
    {"id": "hubble", "name": "Hubble Space Telescope", "category": "space_telescope", "status": "live-feed-ready",
     "parent": "Earth", "altitude_km": 535, "velocity_km_per_second": 7.59},
    {"id": "tiangong", "name": "Tiangong Space Station", "category": "space_station", "status": "catalogue",
     "parent": "Earth", "altitude_km": 390, "velocity_km_per_second": 7.68},
    {"id": "voyager-1", "name": "Voyager 1", "category": "deep_space_probe", "status": "educational-marker",
     "parent": "Sun"},
    {"id": "c2023-a3", "name": "Comet C/2023 A3", "category": "comet", "status": "educational-marker",
     "parent": "Sun"},
]


def _bad_request(call):
    try:
        return call()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/solar-system/positions")
def solar_system_positions(datetime_value: str = Query(alias="datetime")):
    return _bad_request(lambda: core.astronomy.solar_system_positions(parse_datetime(datetime_value)))


@router.get("/moon")
def moon_information(datetime_value: str = Query(alias="datetime")):
    return _bad_request(lambda: core.astronomy.moon_information(parse_datetime(datetime_value)))


@router.get("/stars/search")
def search_stars(q: str = Query(default="", max_length=80), limit: int = Query(default=100, ge=1, le=500)):
    return core.astronomy.search_stars(q, limit)


@router.get("/local-sky")
def local_sky(
    latitude: float = Query(ge=-90, le=90),
    longitude: float = Query(ge=-180, le=180),
    datetime_value: str = Query(alias="datetime"),
    minimum_altitude: float = Query(default=0, ge=-90, le=90),
):
    return _bad_request(
        lambda: core.astronomy.local_sky(latitude, longitude, parse_datetime(datetime_value), minimum_altitude)
    )


@router.get("/asteroids/close-approaches")
def asteroid_close_approaches(
    start_date: date = Query(default_factory=date.today),
    end_date: date | None = Query(default=None),
):
    try:
        return core.space_data.asteroid_close_approaches(start_date, end_date or start_date)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # NASA feed down or rate-limited
        raise HTTPException(status_code=503, detail=f"NASA asteroid data is unavailable: {exc}") from exc


@router.get("/tracked-objects")
def tracked_objects():
    return {"position_status": "mixed", "objects": TRACKED_OBJECTS}


@router.get("/dashboard-data")
def dashboard_data(
    datetime_value: str = Query(alias="datetime"),
    latitude: float = Query(default=12.9716, ge=-90, le=90),
    longitude: float = Query(default=77.5946, ge=-180, le=180),
):
    when = parse_datetime(datetime_value)
    solar = core.astronomy.solar_system_positions(when)
    return {
        "observation_time_utc": solar["observation_time_utc"],
        "observer": {"latitude": latitude, "longitude": longitude},
        "solar_system": solar,
        "moon": core.astronomy.moon_information(when),
        "local_sky": core.astronomy.local_sky(latitude, longitude, when, 0),
        "tracked_objects": tracked_objects(),
    }


@router.post("/sky", response_model=SkyResponse)
def create_sky_chart(request: SkyRequest) -> SkyResponse:
    objects, utc_datetime, image_path = _bad_request(
        lambda: generate_sky_chart(
            latitude=request.latitude,
            longitude=request.longitude,
            observation_datetime=request.datetime,
            minimum_altitude=request.minimum_altitude,
            output_directory=OUTPUT_DIR,
        )
    )
    return SkyResponse(
        observer_latitude=request.latitude,
        observer_longitude=request.longitude,
        observation_time_utc=utc_datetime,
        visible_objects=[VisibleObject(**item) for item in objects],
        image_path=str(image_path),
    )


@router.get("/sky-image/{filename}")
def get_sky_image(filename: str) -> FileResponse:
    image_path = OUTPUT_DIR / Path(filename).name
    if not image_path.exists():
        raise HTTPException(status_code=404, detail="Image not found.")
    return FileResponse(image_path, media_type="image/png")
