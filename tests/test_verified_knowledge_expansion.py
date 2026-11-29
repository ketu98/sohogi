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


def test_fact_dataset_is_substantially_expanded():
    assert len(service()._facts) >= 30


def assert_answer(question: str, expected: str):
    result = service().answer(question, use_ai=False)
    assert result["answer_mode"] == "verified Sohogi fact record"
    assert expected.lower() in result["answer"].lower()


def test_core_astronomy_answers():
    assert_answer(
        "Why does the Moon change shape?",
        "different portions of its sunlit half",
    )
    assert_answer(
        "Why is Venus hotter than Mercury?",
        "greenhouse effect",
    )
    assert_answer(
        "Could Jupiter become a star?",
        "far too low in mass",
    )


def test_orbital_answers():
    assert_answer(
        "What is a geostationary satellite?",
        "appears fixed",
    )
    assert_answer(
        "Why don't satellites fall to Earth?",
        "continuously falling",
    )
    assert_answer(
        "What is escape velocity?",
        "11.2 kilometres per second",
    )


def test_rocket_and_propulsion_answers():
    assert_answer(
        "Why do rockets have stages?",
        "discard empty tanks",
    )
    assert_answer(
        "How does a rocket produce thrust?",
        "accelerates exhaust mass backward",
    )
    assert_answer(
        "How does staged combustion work?",
        "preburner",
    )
    assert_answer(
        "How does an ion engine work?",
        "accelerates the ions",
    )


def test_space_travel_and_human_spaceflight_answers():
    assert_answer(
        "How long does it take to travel to Mars?",
        "six to nine months",
    )
    assert_answer(
        "Why do astronauts float?",
        "continuous free fall",
    )
    assert_answer(
        "Why is landing a large spacecraft on Mars difficult?",
        "too thin",
    )


def test_small_body_and_space_weather_answers():
    assert_answer(
        "What is the difference between an asteroid and a comet?",
        "volatile ice",
    )
    assert_answer(
        "What is the difference between a solar flare and a CME?",
        "electromagnetic radiation",
    )


def test_unsupported_question_does_not_confidently_guess():
    result = service().answer(
        "What colour is an unknown hypothetical planet in another universe?",
        use_ai=False,
    )
    assert result["answer_mode"] != "verified Sohogi fact record"
    assert "not enough verified" in result["answer"].lower() or (
        result["confidence"] == "low"
    )
