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


def service() -> SpaceQuestionService:
    return SpaceQuestionService(
        advanced_learning_service=AdvancedLearningService(
            DATA / "advanced_learning_modules.json"
        ),
        learning_service=LearningService(
            DATA / "learning_topics.json"
        ),
        knowledge_service=SpaceKnowledgeService(
            DATA / "space_knowledge.json"
        ),
        launch_systems_service=LaunchSystemsService(DATA),
        spacecraft_service=SpacecraftService(DATA),
        organization_service=OrganizationService(DATA),
    )


def test_sun_will_not_become_black_hole():
    result = service().answer(
        "is our Sun going to be a black hole?",
        use_ai=False,
    )

    assert result["answer_mode"] == "verified Sohogi fact record"
    assert result["answer"].startswith("No.")
    assert "red giant" in result["answer"].lower()
    assert "white dwarf" in result["answer"].lower()
    assert result["matched_records"][0]["id"] == (
        "fact:sun-future-black-hole"
    )


def test_generic_definition_is_blocked_for_sun_relationship():
    result = service().answer(
        "Will our Sun become a black hole?",
        use_ai=False,
    )

    assert "A black hole is a region of spacetime" not in result["answer"]
    assert "far too low in mass" in result["answer"]


def test_black_hole_definition_remains_correct():
    result = service().answer(
        "What is a black hole?",
        use_ai=False,
    )

    assert "region of spacetime" in result["answer"]
    assert result["matched_records"][0]["id"] == (
        "fact:black-hole-definition"
    )


def test_nearest_black_hole_remains_correct():
    result = service().answer(
        "What is the closest detected black hole?",
        use_ai=False,
    )

    assert "Gaia BH1" in result["answer"]
    assert result["matched_records"][0]["id"] == (
        "fact:nearest-known-black-hole"
    )


def test_what_is_is_not_yes_no_intent():
    intents = service()._detect_intents(
        "What is a black hole?"
    )

    assert "definition" in intents
    assert "yes_no" not in intents


def test_generic_single_entity_fact_cannot_answer_two_entity_query():
    generic = next(
        fact
        for fact in service()._facts
        if fact["id"] == "black-hole-definition"
    )

    score = service()._fact_score(
        generic,
        "Will the Sun become a black hole?",
        {"star", "black hole"},
        {"future", "transformation", "yes_no"},
    )

    assert score < 0
