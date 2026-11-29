import re
from pathlib import Path

from app.services.advanced_learning import AdvancedLearningService
from app.services.knowledge import SpaceKnowledgeService
from app.services.launch_systems import LaunchSystemsService
from app.services.learning import LearningService
from app.services.organizations import OrganizationService
from app.services.space_questions import SpaceQuestionService
from app.services.spacecraft import SpacecraftService


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "app" / "data"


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


def test_curriculum_hidden_rule_exists():
    css = (
        ROOT / "app/static/advanced-academy.css"
    ).read_text(encoding="utf-8")

    assert ".module-card[hidden]" in css
    assert "display: none !important" in css


def test_space_question_search_finds_engine_content():
    matches = service().search(
        "How does a staged combustion rocket engine work?"
    )

    assert matches
    assert any(
        "engine" in match["entity_type"]
        or "engine" in match["title"].lower()
        or "combustion" in match["text"].lower()
        for match in matches[:5]
    )


def test_local_answer_contains_resources():
    payload = service().answer(
        "Why do rockets use multiple stages?",
        use_ai=False,
    )

    assert payload["answer"]
    assert payload["confidence"] in {"high", "medium", "low"}
    assert payload["resources"]["sohogi"]
    assert payload["resources"]["research"]
    assert payload["resources"]["videos"]


def test_asteroid_question_returns_relevant_records():
    payload = service().answer(
        "What is the difference between an asteroid and a comet?",
        use_ai=False,
    )

    assert payload["matched_records"]
    combined = " ".join(
        item["title"].lower()
        for item in payload["matched_records"]
    )
    assert (
        "celestial" in combined
        or "asteroid" in combined
        or "comet" in combined
    )


def test_question_desk_route_and_assets_are_registered():
    main = (ROOT / "app/main.py").read_text(encoding="utf-8")
    template = (
        ROOT / "app/templates/space-question-desk.html"
    ).read_text(encoding="utf-8")

    assert '@app.get("/space-question-desk")' in main
    assert '@app.post("/space-question")' in main
    assert "Ask space questions" in template
    assert re.search(r"space-question-desk\.css\?v=\d+\.\d+\.\d+", template)
    assert re.search(r"space-question-desk\.js\?v=\d+\.\d+\.\d+", template)
