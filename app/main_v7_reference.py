from __future__ import annotations

import json
import math
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request as UrlRequest, urlopen

from astropy import units as u
from astropy.coordinates import (
    AltAz,
    EarthLocation,
    SkyCoord,
    get_body,
    get_body_barycentric,
    get_sun,
    solar_system_ephemeris,
)
from astropy.time import Time
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from skyfield.api import EarthSatellite, load

from .catalog import BRIGHT_STARS
from .models import SkyRequest, SkyResponse, VisibleObject
from .sky_engine import generate_sky_chart

BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR.parent / "cache"
CACHE_DIR.mkdir(exist_ok=True)

app = FastAPI(
    title="Sohogi Sky and Space Intelligence API",
    version="0.7.0",
    description=(
        "Date-aware planetary calculations with dedicated visual Moon and star explorers, "
        "satellite propagation and NASA asteroid feeds."
    ),
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

SOLAR_SYSTEM_BODIES = [
    "mercury",
    "venus",
    "earth",
    "mars",
    "jupiter",
    "saturn",
    "uranus",
    "neptune",
]

SATELLITES = {
    "iss": {
        "name": "International Space Station",
        "catalog_number": 25544,
    },
    "hubble": {
        "name": "Hubble Space Telescope",
        "catalog_number": 20580,
    },
}

TLE_CACHE_SECONDS = 2 * 60 * 60
HTTP_TIMEOUT_SECONDS = 15


def parse_datetime(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Use ISO-8601, for example 2026-08-02T15:30:00Z.",
        ) from exc

    if parsed.tzinfo is None:
        raise HTTPException(
            status_code=400,
            detail="Datetime must include a timezone offset.",
        )

    return parsed.astimezone(timezone.utc)


def fetch_text(url: str) -> str:
    request = UrlRequest(
        url,
        headers={"User-Agent": "Sohogi-Space-Intelligence/0.5.1"},
    )
    with urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
        return response.read().decode("utf-8")


def fetch_json(url: str) -> dict[str, Any]:
    return json.loads(fetch_text(url))


def tle_cache_path(catalog_number: int) -> Path:
    return CACHE_DIR / f"tle_{catalog_number}.txt"


def read_cached_tle(catalog_number: int) -> tuple[str, str, str] | None:
    path = tle_cache_path(catalog_number)
    if not path.exists():
        return None

    if time.time() - path.stat().st_mtime > TLE_CACHE_SECONDS:
        return None

    lines = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    if len(lines) < 3:
        return None

    return lines[0], lines[1], lines[2]


def download_tle(catalog_number: int) -> tuple[str, str, str]:
    cached = read_cached_tle(catalog_number)
    if cached:
        return cached

    query = urlencode({"CATNR": catalog_number, "FORMAT": "TLE"})
    url = f"https://celestrak.org/NORAD/elements/gp.php?{query}"
    text = fetch_text(url)

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    if (
        len(lines) < 3
        or not lines[1].startswith("1 ")
        or not lines[2].startswith("2 ")
    ):
        raise ValueError("The satellite orbital feed did not return a valid TLE.")

    tle_cache_path(catalog_number).write_text(
        "\n".join(lines[:3]) + "\n",
        encoding="utf-8",
    )

    return lines[0], lines[1], lines[2]


def moon_phase_details(observation_time: Time) -> dict[str, Any]:
    def illumination_at(value: Time) -> tuple[float, float]:
        moon_position = get_body("moon", value)
        sun_position = get_sun(value)
        angle = float(moon_position.separation(sun_position).to_value(u.deg))
        fraction = (1 - math.cos(math.radians(angle))) / 2
        return fraction, angle

    illuminated_fraction, elongation = illumination_at(observation_time)
    later_fraction, _ = illumination_at(observation_time + 6 * u.hour)
    waxing = later_fraction > illuminated_fraction

    if illuminated_fraction < 0.02:
        phase_name = "New Moon"
    elif illuminated_fraction < 0.48:
        phase_name = "Waxing Crescent" if waxing else "Waning Crescent"
    elif illuminated_fraction < 0.52:
        phase_name = "First Quarter" if waxing else "Last Quarter"
    elif illuminated_fraction < 0.98:
        phase_name = "Waxing Gibbous" if waxing else "Waning Gibbous"
    else:
        phase_name = "Full Moon"

    return {
        "phase_name": phase_name,
        "waxing": waxing,
        "illuminated_fraction": round(illuminated_fraction, 4),
        "illumination_percent": round(illuminated_fraction * 100, 2),
        "sun_moon_elongation_degrees": round(elongation, 3),
    }


@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={},
    )


@app.get("/moon-view")
def moon_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="moon.html",
        context={},
    )


@app.get("/stars-view")
def stars_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="stars.html",
        context={},
    )


@app.get("/local-sky-view")
def local_sky_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="local-sky.html",
        context={},
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "healthy",
        "application": "Sohogi Sky and Space Intelligence",
        "version": "0.7.0",
    }


@app.get("/solar-system/positions")
def solar_system_positions(
    datetime_value: str = Query(alias="datetime"),
) -> dict[str, Any]:
    utc_datetime = parse_datetime(datetime_value)
    observation_time = Time(utc_datetime)
    positions: list[dict[str, Any]] = []

    with solar_system_ephemeris.set("builtin"):
        sun_position = get_body_barycentric("sun", observation_time)

        positions.append(
            {
                "name": "Sun",
                "x_au": 0.0,
                "y_au": 0.0,
                "z_au": 0.0,
                "distance_au": 0.0,
                "position_source": "Astropy ephemeris",
            }
        )

        for body_name in SOLAR_SYSTEM_BODIES + ["moon"]:
            body_position = get_body_barycentric(
                body_name,
                observation_time,
            )
            heliocentric = body_position - sun_position

            x = float(heliocentric.x.to_value(u.au))
            y = float(heliocentric.y.to_value(u.au))
            z = float(heliocentric.z.to_value(u.au))
            distance = math.sqrt(x * x + y * y + z * z)

            positions.append(
                {
                    "name": body_name.title(),
                    "x_au": round(x, 9),
                    "y_au": round(y, 9),
                    "z_au": round(z, 9),
                    "distance_au": round(distance, 9),
                    "position_source": "Astropy ephemeris",
                }
            )

        phase = moon_phase_details(observation_time)

    return {
        "observation_time_utc": utc_datetime.isoformat(),
        "reference_frame": "Heliocentric Cartesian coordinates",
        "unit": "astronomical unit",
        "moon_phase": phase,
        "positions": positions,
    }


@app.get("/moon")
def moon_information(
    datetime_value: str = Query(alias="datetime"),
) -> dict[str, Any]:
    utc_datetime = parse_datetime(datetime_value)
    observation_time = Time(utc_datetime)

    with solar_system_ephemeris.set("builtin"):
        moon = get_body("moon", observation_time)
        result = moon_phase_details(observation_time)

    result.update(
        {
            "observation_time_utc": utc_datetime.isoformat(),
            "distance_from_earth_km": round(
                float(moon.distance.to_value(u.km)),
                2,
            ),
            "right_ascension_degrees": round(
                float(moon.ra.to_value(u.deg)),
                5,
            ),
            "declination_degrees": round(
                float(moon.dec.to_value(u.deg)),
                5,
            ),
        }
    )

    return result


@app.get("/stars/search")
def search_stars(
    q: str = Query(default="", max_length=80),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    search = q.strip().lower()

    matches = [
        {
            "name": star["name"],
            "right_ascension_degrees": star["ra"],
            "declination_degrees": star["dec"],
            "catalogue": "Sohogi starter bright-star catalogue",
        }
        for star in BRIGHT_STARS
        if not search or search in star["name"].lower()
    ][:limit]

    return {
        "query": q,
        "count": len(matches),
        "stars": matches,
    }


@app.get("/satellites/{satellite_key}/position")
def satellite_position(
    satellite_key: str,
    datetime_value: str = Query(alias="datetime"),
) -> dict[str, Any]:
    key = satellite_key.lower()
    satellite_info = SATELLITES.get(key)

    if not satellite_info:
        raise HTTPException(
            status_code=404,
            detail=(
                "Unknown satellite. Available keys: "
                f"{', '.join(SATELLITES)}"
            ),
        )

    utc_datetime = parse_datetime(datetime_value)

    try:
        name, line1, line2 = download_tle(
            satellite_info["catalog_number"]
        )

        ts = load.timescale()
        satellite = EarthSatellite(line1, line2, name, ts)
        skyfield_time = ts.from_datetime(utc_datetime)
        geocentric = satellite.at(skyfield_time)
        subpoint = geocentric.subpoint()

        x, y, z = [
            float(value)
            for value in geocentric.position.km
        ]

        return {
            "name": satellite_info["name"],
            "catalog_number": satellite_info["catalog_number"],
            "observation_time_utc": utc_datetime.isoformat(),
            "position_source": (
                "CelesTrak GP/TLE propagated with Skyfield SGP4"
            ),
            "geocentric_position_km": {
                "x": round(x, 3),
                "y": round(y, 3),
                "z": round(z, 3),
            },
            "subpoint": {
                "latitude_degrees": round(
                    float(subpoint.latitude.degrees),
                    5,
                ),
                "longitude_degrees": round(
                    float(subpoint.longitude.degrees),
                    5,
                ),
                "elevation_km": round(
                    float(subpoint.elevation.km),
                    3,
                ),
            },
            "tle_epoch": satellite.epoch.utc_iso(),
            "freshness_warning": (
                "Accuracy depends on the age and quality of the current TLE."
            ),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Live satellite data is temporarily unavailable. "
                f"Details: {exc}"
            ),
        ) from exc


@app.get("/asteroids/close-approaches")
def asteroid_close_approaches(
    start_date: date = Query(default_factory=date.today),
    end_date: date | None = Query(default=None),
) -> dict[str, Any]:
    actual_end = end_date or start_date

    if actual_end < start_date:
        raise HTTPException(
            status_code=400,
            detail="end_date cannot precede start_date.",
        )

    if actual_end - start_date > timedelta(days=7):
        raise HTTPException(
            status_code=400,
            detail="The date interval cannot exceed seven days.",
        )

    api_key = os.getenv("NASA_API_KEY", "DEMO_KEY")

    query = urlencode(
        {
            "start_date": start_date.isoformat(),
            "end_date": actual_end.isoformat(),
            "api_key": api_key,
        }
    )

    try:
        payload = fetch_json(
            f"https://api.nasa.gov/neo/rest/v1/feed?{query}"
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"NASA asteroid data is unavailable: {exc}",
        ) from exc

    objects: list[dict[str, Any]] = []

    for approach_date, entries in payload.get(
        "near_earth_objects",
        {},
    ).items():
        for entry in entries:
            approaches = entry.get("close_approach_data", [])

            earth_approach = next(
                (
                    item
                    for item in approaches
                    if item.get("orbiting_body") == "Earth"
                ),
                approaches[0] if approaches else None,
            )

            if not earth_approach:
                continue

            diameter = (
                entry.get("estimated_diameter", {})
                .get("meters", {})
            )
            miss = earth_approach.get("miss_distance", {})
            velocity = earth_approach.get(
                "relative_velocity",
                {},
            )

            objects.append(
                {
                    "id": entry.get("id"),
                    "name": entry.get("name"),
                    "approach_date": approach_date,
                    "close_approach_time": earth_approach.get(
                        "close_approach_date_full"
                    ),
                    "potentially_hazardous": entry.get(
                        "is_potentially_hazardous_asteroid"
                    ),
                    "estimated_diameter_meters": {
                        "minimum": diameter.get(
                            "estimated_diameter_min"
                        ),
                        "maximum": diameter.get(
                            "estimated_diameter_max"
                        ),
                    },
                    "miss_distance_km": float(
                        miss.get("kilometers", 0)
                    ),
                    "miss_distance_lunar": float(
                        miss.get("lunar", 0)
                    ),
                    "relative_velocity_km_per_second": float(
                        velocity.get(
                            "kilometers_per_second",
                            0,
                        )
                    ),
                    "nasa_jpl_url": entry.get("nasa_jpl_url"),
                }
            )

    objects.sort(
        key=lambda item: item["miss_distance_km"]
    )

    return {
        "source": "NASA JPL NeoWs",
        "start_date": start_date.isoformat(),
        "end_date": actual_end.isoformat(),
        "count": len(objects),
        "objects": objects,
    }



@app.get("/local-sky")
def local_sky(
    latitude: float = Query(ge=-90, le=90),
    longitude: float = Query(ge=-180, le=180),
    datetime_value: str = Query(alias="datetime"),
    minimum_altitude: float = Query(default=0, ge=-90, le=90),
) -> dict[str, Any]:
    utc_datetime = parse_datetime(datetime_value)
    observation_time = Time(utc_datetime)

    location = EarthLocation(
        lat=latitude * u.deg,
        lon=longitude * u.deg,
    )
    altaz_frame = AltAz(
        obstime=observation_time,
        location=location,
    )

    objects: list[dict[str, Any]] = []

    def add_object(
        name: str,
        category: str,
        coordinate: SkyCoord,
        apparent_magnitude: float | None = None,
    ) -> None:
        altaz = coordinate.transform_to(altaz_frame)
        altitude = float(altaz.alt.to_value(u.deg))
        azimuth = float(altaz.az.to_value(u.deg))

        if altitude < minimum_altitude:
            return

        objects.append(
            {
                "name": name,
                "category": category,
                "altitude_degrees": round(altitude, 4),
                "azimuth_degrees": round(azimuth, 4),
                "right_ascension_degrees": round(
                    float(coordinate.icrs.ra.to_value(u.deg)),
                    5,
                ),
                "declination_degrees": round(
                    float(coordinate.icrs.dec.to_value(u.deg)),
                    5,
                ),
                "apparent_magnitude": apparent_magnitude,
            }
        )

    with solar_system_ephemeris.set("builtin"):
        add_object(
            "Moon",
            "moon",
            get_body("moon", observation_time, location),
        )

        for planet_name in [
            "mercury",
            "venus",
            "mars",
            "jupiter",
            "saturn",
            "uranus",
            "neptune",
        ]:
            add_object(
                planet_name.title(),
                "planet",
                get_body(
                    planet_name,
                    observation_time,
                    location,
                ),
            )

    for star in BRIGHT_STARS:
        coordinate = SkyCoord(
            ra=star["ra"] * u.deg,
            dec=star["dec"] * u.deg,
            frame="icrs",
        )
        add_object(
            star["name"],
            "star",
            coordinate,
        )

    objects.sort(
        key=lambda item: item["altitude_degrees"],
        reverse=True,
    )

    return {
        "observer": {
            "latitude": latitude,
            "longitude": longitude,
        },
        "observation_time_utc": utc_datetime.isoformat(),
        "minimum_altitude_degrees": minimum_altitude,
        "count": len(objects),
        "objects": objects,
    }


@app.post("/sky", response_model=SkyResponse)
def create_sky_chart(request: SkyRequest) -> SkyResponse:
    try:
        objects, utc_datetime, image_path = generate_sky_chart(
            latitude=request.latitude,
            longitude=request.longitude,
            observation_datetime=request.datetime,
            minimum_altitude=request.minimum_altitude,
            output_directory=Path("output"),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Sky chart generation failed: {exc}",
        ) from exc

    return SkyResponse(
        observer_latitude=request.latitude,
        observer_longitude=request.longitude,
        observation_time_utc=utc_datetime,
        visible_objects=[
            VisibleObject(**item)
            for item in objects
        ],
        image_path=str(image_path),
    )


@app.get("/sky-image/{filename}")
def get_sky_image(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    image_path = Path("output") / safe_name

    if not image_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Image not found.",
        )

    return FileResponse(
        image_path,
        media_type="image/png",
    )
