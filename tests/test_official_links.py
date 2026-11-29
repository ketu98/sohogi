from pathlib import Path

from app.services.knowledge import SpaceKnowledgeService


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def service() -> SpaceKnowledgeService:
    return SpaceKnowledgeService(
        PROJECT_ROOT / "app" / "data" / "space_knowledge.json"
    )


def test_every_mission_has_safe_link_state() -> None:
    missions = service().missions()

    assert missions

    for mission in missions:
        link = mission["official_link"]
        assert link["kind"] in {
            "mission",
            "agency",
            "unavailable",
        }

        if link["url"]:
            assert link["url"].startswith(("http://", "https://"))


def test_apollo_11_uses_verified_mission_page() -> None:
    mission = service().mission("apollo-11")

    assert mission is not None
    assert mission["official_link"]["kind"] == "mission"
    assert mission["official_link"]["url"] == (
        "https://www.nasa.gov/mission/apollo-11/"
    )


def test_missing_mission_url_uses_agency_fallback() -> None:
    mission = service().mission("mars-express")

    assert mission is not None
    assert mission["official_link"]["kind"] in {
        "mission",
        "agency",
    }
    assert mission["official_link"]["url"]
