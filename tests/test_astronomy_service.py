from datetime import datetime

from app.services.astronomy import AstronomyService


def test_solar_system_contains_planets() -> None:
    service = AstronomyService()
    result = service.solar_system_positions(
        datetime.fromisoformat("2026-08-02T15:30:00+00:00")
    )

    names = {item["name"] for item in result["positions"]}

    assert "Earth" in names
    assert "Mars" in names
    assert "Neptune" in names


def test_moon_has_valid_illumination() -> None:
    service = AstronomyService()
    result = service.moon_information(
        datetime.fromisoformat("2026-08-02T15:30:00+00:00")
    )

    assert 0 <= result["illumination_percent"] <= 100
    assert result["distance_from_earth_km"] > 300_000


def test_local_sky_contract() -> None:
    service = AstronomyService()
    result = service.local_sky(
        12.9716,
        77.5946,
        datetime.fromisoformat("2026-08-02T15:30:00+00:00"),
        0,
    )

    assert result["observer"]["latitude"] == 12.9716
    assert isinstance(result["objects"], list)
