from pathlib import Path

from app.services.launch_systems import LaunchSystemsService
from app.services.knowledge import SpaceKnowledgeService


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def launch_service() -> LaunchSystemsService:
    return LaunchSystemsService(PROJECT_ROOT / "app" / "data")


def knowledge_service() -> SpaceKnowledgeService:
    return SpaceKnowledgeService(
        PROJECT_ROOT / "app" / "data" / "space_knowledge.json"
    )


def test_isro_launchers_include_pslv_gslv_lvm3() -> None:
    vehicles = launch_service().launch_vehicles(agency_id="isro")
    ids = {item["id"] for item in vehicles}

    assert {"pslv", "gslv-mk-ii", "lvm3", "sslv"}.issubset(ids)


def test_lvm3_has_ce20_and_payload_capacity() -> None:
    vehicle = launch_service().launch_vehicle("lvm3")

    assert vehicle is not None
    assert any(
        engine["id"] == "ce-20"
        for engine in vehicle["engines"]
    )
    assert any(
        capacity["orbit"] == "Geosynchronous transfer orbit"
        for capacity in vehicle["payload_capacity"]
    )


def test_chandrayaan_payload_is_linked_to_lvm3() -> None:
    payload = launch_service().payload_for_mission("chandrayaan-3")

    assert payload is not None
    assert payload["launcher"]["id"] == "lvm3"
    assert "Pragyan Rover" in {
        component["name"]
        for component in payload["components"]
    }


def test_pslv_name_resolves_from_mission_launcher() -> None:
    vehicle = launch_service().resolve_vehicle_from_name("PSLV-XL")

    assert vehicle is not None
    assert vehicle["id"] == "pslv"


def test_every_agency_can_be_queried_for_launch_systems() -> None:
    agencies = knowledge_service().agencies()

    for agency in agencies:
        results = launch_service().launch_vehicles(
            agency_id=agency["id"]
        )
        assert isinstance(results, list)
