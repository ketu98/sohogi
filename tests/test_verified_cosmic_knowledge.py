from pathlib import Path
from app.services.advanced_learning import AdvancedLearningService
from app.services.knowledge import SpaceKnowledgeService
from app.services.launch_systems import LaunchSystemsService
from app.services.learning import LearningService
from app.services.organizations import OrganizationService
from app.services.space_questions import SpaceQuestionService
from app.services.spacecraft import SpacecraftService

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "app/data"

def service():
    return SpaceQuestionService(
        advanced_learning_service=AdvancedLearningService(DATA / "advanced_learning_modules.json"),
        learning_service=LearningService(DATA / "learning_topics.json"),
        knowledge_service=SpaceKnowledgeService(DATA / "space_knowledge.json"),
        launch_systems_service=LaunchSystemsService(DATA),
        spacecraft_service=SpacecraftService(DATA),
        organization_service=OrganizationService(DATA),
    )

def test_nearest_black_hole_is_verified_and_correct():
    result = service().answer(
        "What is teh nearest Blackhole deatcted?",
        use_ai=False,
    )
    assert result["answer_mode"] == "verified Sohogi fact record"
    assert "Gaia BH1" in result["answer"]
    assert "1,500" in result["answer"] or "1,560" in result["answer"]
    assert "Sunlight reaches Earth" not in result["answer"]

def test_black_hole_search_does_not_rank_generic_star_first():
    matches = service().search("nearest black hole detected")
    assert matches
    assert "black hole" in matches[0]["text"].lower()

def test_nearest_star_remains_a_different_fact():
    result = service().answer("What is the nearest star?", use_ai=False)
    assert "the Sun" in result["answer"]
    assert "Gaia BH1" not in result["answer"]

def test_cosmic_advanced_modules_added():
    modules = AdvancedLearningService(DATA / "advanced_learning_modules.json").modules()
    ids = {m["id"] for m in modules}
    assert {
        "black-holes-deep-dive",
        "stellar-remnants",
        "galaxies-cosmic-structure",
        "active-galaxies-quasars",
        "exoplanet-science",
    }.issubset(ids)

def test_verified_sources_are_returned():
    result = service().answer("closest black hole to Earth", use_ai=False)
    urls = [item["url"] for item in result["resources"]["official"]]
    assert any("nasa.gov" in url for url in urls)
    assert any("esa.int" in url for url in urls)
