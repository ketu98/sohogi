from pathlib import Path

from app.services.learning import LearningService


ROOT = Path(__file__).resolve().parents[1]


def service() -> LearningService:
    return LearningService(
        ROOT / "app" / "data" / "learning_topics.json"
    )


def test_learning_hub_has_core_topics() -> None:
    ids = {item["id"] for item in service().topics()}

    assert "rocket-liftoff" in ids
    assert "rocket-stages" in ids
    assert "orbit" in ids
    assert "moon-phases" in ids
    assert "spacecraft" in ids


def test_every_topic_has_layered_explanation() -> None:
    for topic in service().topics():
        assert topic["summary"]
        assert topic["analogy"]
        assert topic["real_example"]
        assert topic["deep_dive"]
        assert topic["links"]


def test_audience_filters_work() -> None:
    beginners = service().topics(audience="Beginner")
    explorers = service().topics(audience="Explorer")

    assert beginners
    assert explorers
    assert all(item["audience"] == "Beginner" for item in beginners)
    assert all(item["audience"] == "Explorer" for item in explorers)
