from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from astropy import units as u
from astropy.coordinates import (
    AltAz,
    EarthLocation,
    SkyCoord,
    get_body,
    get_sun,
    solar_system_ephemeris,
)
from astropy.time import Time

from .catalog import BRIGHT_STARS

PLANETS = [
    "mercury",
    "venus",
    "mars",
    "jupiter",
    "saturn",
    "uranus",
    "neptune",
]


def _ensure_aware_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError(
            "Datetime must include a timezone offset, for example "
            "'2026-08-02T21:00:00+05:30'."
        )
    return value.astimezone(timezone.utc)


def calculate_visible_objects(
    latitude: float,
    longitude: float,
    observation_datetime: datetime,
    minimum_altitude: float = 0,
) -> tuple[list[dict], datetime]:
    utc_datetime = _ensure_aware_datetime(observation_datetime)

    location = EarthLocation(
        lat=latitude * u.deg,
        lon=longitude * u.deg,
    )
    observation_time = Time(utc_datetime)
    altaz_frame = AltAz(obstime=observation_time, location=location)

    visible_objects: list[dict] = []

    def add_if_visible(name: str, category: str, coordinate: SkyCoord) -> None:
        altaz = coordinate.transform_to(altaz_frame)
        altitude = float(altaz.alt.deg)
        azimuth = float(altaz.az.deg)

        if altitude >= minimum_altitude:
            visible_objects.append(
                {
                    "name": name,
                    "category": category,
                    "altitude_degrees": round(altitude, 2),
                    "azimuth_degrees": round(azimuth, 2),
                }
            )

    with solar_system_ephemeris.set("builtin"):
        add_if_visible("Sun", "star", get_sun(observation_time))
        add_if_visible("Moon", "moon", get_body("moon", observation_time, location))

        for planet in PLANETS:
            add_if_visible(
                planet.title(),
                "planet",
                get_body(planet, observation_time, location),
            )

    for star in BRIGHT_STARS:
        star_coordinate = SkyCoord(
            ra=star["ra"] * u.deg,
            dec=star["dec"] * u.deg,
            frame="icrs",
        )
        add_if_visible(star["name"], "star", star_coordinate)

    visible_objects.sort(
        key=lambda item: item["altitude_degrees"],
        reverse=True,
    )
    return visible_objects, utc_datetime


def render_sky_chart(
    visible_objects: list[dict],
    latitude: float,
    longitude: float,
    observation_datetime_utc: datetime,
    output_path: Path,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    figure = plt.figure(figsize=(10, 10))
    axis = figure.add_subplot(111, projection="polar")

    axis.set_theta_zero_location("N")
    axis.set_theta_direction(-1)
    axis.set_rlim(90, 0)
    axis.set_rticks([0, 15, 30, 45, 60, 75, 90])
    axis.set_yticklabels(
        ["90°", "75°", "60°", "45°", "30°", "15°", "Horizon"]
    )
    axis.set_thetagrids(
        [0, 90, 180, 270],
        labels=["North", "East", "South", "West"],
    )

    marker_sizes = {
        "planet": 90,
        "moon": 140,
        "star": 35,
    }

    for item in visible_objects:
        theta = np.deg2rad(item["azimuth_degrees"])
        radius = 90 - item["altitude_degrees"]
        size = marker_sizes.get(item["category"], 35)

        axis.scatter(theta, radius, s=size)
        axis.annotate(
            item["name"],
            (theta, radius),
            xytext=(5, 5),
            textcoords="offset points",
            fontsize=9,
        )

    axis.set_title(
        "Sohogi Sky Intelligence\n"
        f"Latitude {latitude:.4f}, Longitude {longitude:.4f}\n"
        f"{observation_datetime_utc.isoformat()}",
        va="bottom",
    )

    figure.tight_layout()
    figure.savefig(output_path, dpi=180, bbox_inches="tight")
    plt.close(figure)
    return output_path


def generate_sky_chart(
    latitude: float,
    longitude: float,
    observation_datetime: datetime,
    minimum_altitude: float = 0,
    output_directory: Path | str = "output",
) -> tuple[list[dict], datetime, Path]:
    objects, utc_datetime = calculate_visible_objects(
        latitude=latitude,
        longitude=longitude,
        observation_datetime=observation_datetime,
        minimum_altitude=minimum_altitude,
    )

    safe_timestamp = utc_datetime.strftime("%Y%m%d_%H%M%S")
    output_path = Path(output_directory) / f"sky_{safe_timestamp}.png"

    render_sky_chart(
        visible_objects=objects,
        latitude=latitude,
        longitude=longitude,
        observation_datetime_utc=utc_datetime,
        output_path=output_path,
    )

    return objects, utc_datetime, output_path
