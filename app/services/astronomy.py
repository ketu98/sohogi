from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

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

from app.catalog import BRIGHT_STARS

PLANETS = [
    "mercury",
    "venus",
    "earth",
    "mars",
    "jupiter",
    "saturn",
    "uranus",
    "neptune",
]


def ensure_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("Datetime must include a timezone offset.")
    return value.astimezone(timezone.utc)


def moon_phase_details(observation_time: Time) -> dict[str, Any]:
    moon = get_body("moon", observation_time)
    sun = get_sun(observation_time)

    elongation = float(moon.separation(sun).to_value(u.deg))
    illuminated_fraction = (1 - math.cos(math.radians(elongation))) / 2

    later_time = observation_time + 6 * u.hour
    later_moon = get_body("moon", later_time)
    later_sun = get_sun(later_time)
    later_elongation = float(later_moon.separation(later_sun).to_value(u.deg))
    later_fraction = (1 - math.cos(math.radians(later_elongation))) / 2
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
        "illuminated_fraction": round(illuminated_fraction, 5),
        "illumination_percent": round(illuminated_fraction * 100, 2),
        "sun_moon_elongation_degrees": round(elongation, 4),
    }


class AstronomyService:
    def solar_system_positions(self, value: datetime) -> dict[str, Any]:
        utc_datetime = ensure_aware(value)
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
                    "position_source": "Astropy built-in ephemeris",
                }
            )

            for body_name in PLANETS + ["moon"]:
                body_position = get_body_barycentric(body_name, observation_time)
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
                        "position_source": "Astropy built-in ephemeris",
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

    def moon_information(self, value: datetime) -> dict[str, Any]:
        utc_datetime = ensure_aware(value)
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

    def search_stars(self, query: str, limit: int = 100) -> dict[str, Any]:
        normalized = query.strip().lower()
        stars = [
            {
                "name": star["name"],
                "right_ascension_degrees": star["ra"],
                "declination_degrees": star["dec"],
                "catalogue": "Sohogi bright-star starter catalogue",
            }
            for star in BRIGHT_STARS
            if not normalized or normalized in star["name"].lower()
        ][:limit]

        return {
            "query": query,
            "count": len(stars),
            "stars": stars,
        }

    def local_sky(
        self,
        latitude: float,
        longitude: float,
        value: datetime,
        minimum_altitude: float,
    ) -> dict[str, Any]:
        utc_datetime = ensure_aware(value)
        observation_time = Time(utc_datetime)
        location = EarthLocation(
            lat=latitude * u.deg,
            lon=longitude * u.deg,
        )
        frame = AltAz(
            obstime=observation_time,
            location=location,
        )
        objects: list[dict[str, Any]] = []

        def add_object(name: str, category: str, coordinate: SkyCoord) -> None:
            altaz = coordinate.transform_to(frame)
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
                }
            )

        with solar_system_ephemeris.set("builtin"):
            add_object(
                "Moon",
                "moon",
                get_body("moon", observation_time, location),
            )

            for planet_name in PLANETS:
                if planet_name == "earth":
                    continue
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
            add_object(
                star["name"],
                "star",
                SkyCoord(
                    ra=star["ra"] * u.deg,
                    dec=star["dec"] * u.deg,
                    frame="icrs",
                ),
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
