"""Guards for the Learn Space lesson library."""
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

LESSONS = json.loads((Path(__file__).resolve().parents[1] / "app/data/learning_topics.json").read_text(encoding="utf-8"))
REQUIRED = ["id", "title", "category", "audience", "summary", "analogy", "real_example", "deep_dive", "links", "visual", "quiz"]


def test_at_least_100_lessons_with_unique_ids():
    assert len(LESSONS) >= 100
    ids = [lesson["id"] for lesson in LESSONS]
    assert len(ids) == len(set(ids))


def test_every_lesson_is_complete():
    for lesson in LESSONS:
        assert all(lesson.get(field) for field in REQUIRED), lesson["id"]
        assert lesson["audience"] in ("Beginner", "Explorer")
        quiz = lesson["quiz"]
        assert len(quiz["options"]) == 3 and 0 <= quiz["answer"] < 3 and quiz["explanation"], lesson["id"]
        for link in lesson["links"]:
            assert link["url"].startswith("/"), lesson["id"]


def test_every_lesson_appears_on_the_page():
    html = TestClient(app).get("/learning-hub").text
    for lesson in LESSONS:
        assert f'data-topic="{lesson["id"]}"' in html
