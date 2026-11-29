from pathlib import Path
from app.services.knowledge import SpaceKnowledgeService
from app.services.launch_systems import LaunchSystemsService
from app.services.spacecraft import SpacecraftService

ROOT = Path(__file__).resolve().parents[1]

def test_spacex_is_in_operator_registry():
    agencies = SpaceKnowledgeService(ROOT / "app/data/space_knowledge.json").agencies()
    assert any(a["id"] == "spacex" and a["type"] == "commercial" for a in agencies)

def test_spacex_launch_family_is_available():
    records = LaunchSystemsService(ROOT / "app/data").launch_vehicles(agency_id="spacex")
    assert {"falcon-9", "falcon-heavy", "starship"}.issubset({x["id"] for x in records})

def test_spacex_engines_are_linked():
    engines = LaunchSystemsService(ROOT / "app/data").engines(agency_id="spacex")
    assert {"merlin-1d", "raptor"}.issubset({x["id"] for x in engines})

def test_dragon_is_available():
    craft = SpacecraftService(ROOT / "app/data").spacecraft("spacex")
    assert any(x["id"] == "dragon" for x in craft)
