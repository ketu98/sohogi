"""End-to-end checks through the real app: every page renders with the shared layout, APIs answer."""
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

PAGES = [
    "/", "/solar-system-view", "/earth-view", "/moon-view", "/stars-view", "/local-sky-view",
    "/learning-hub", "/advanced-space-academy", "/space-question-desk",
    "/missions-view", "/missions-view/perseverance", "/agencies-view", "/agencies-view/isro",
    "/organizations-view", "/organizations-view/agnikul", "/launch-vehicles-view", "/launch-vehicles-view/pslv",
    "/engines-view", "/spacecraft-view", "/knowledge-graph-view", "/country-ecosystems-view",
]


@pytest.mark.parametrize("path", PAGES)
def test_every_page_renders(path):
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert len(response.text) > 1500
    # every page uses the shared layout: navigation, splash, design system
    assert 'class="site-nav"' in response.text
    assert 'id="splash"' in response.text
    assert "/static/css/sohogi.css" in response.text


def test_unknown_records_give_404():
    assert client.get("/missions-view/not-a-mission").status_code == 404
    assert client.get("/engines-view/not-an-engine").status_code == 404


def test_home_features_launch_systems():
    html = client.get("/").text
    assert "/launch-vehicles-view" in html
    assert "/engines-view" in html


def test_engine_detail_page():
    engine_id = client.get("/rocket-engines").json()["engines"][0]["id"]
    assert client.get(f"/engines-view/{engine_id}").status_code == 200


def test_ask_space_endpoints_are_registered():
    # Missing body is a validation error (422), proving the POST routes exist.
    assert client.post("/space-question", json={}).status_code == 422
    assert client.post("/space-question-stream", json={}).status_code == 422


def test_stream_returns_ndjson_events(monkeypatch):
    from app import core

    def fake_stream(question, search_web, include_videos):
        yield {"type": "status", "stage": "question", "message": "ok"}
        yield {"type": "complete", "result": {"answer": "42"}}

    monkeypatch.setattr(core.research, "stream_answer", fake_stream)
    response = client.post("/space-question-stream", json={"question": "What is a black hole?"})
    assert response.headers["content-type"].startswith("application/x-ndjson")
    events = [json.loads(line) for line in response.text.splitlines()]
    assert events[-1]["type"] in ("complete", "error")


def test_health():
    assert client.get("/health").json()["status"] == "healthy"


def test_home_shows_bento_at_a_glance():
    html = client.get("/").text
    for marker in ('class="bento"', 'action="/space-question-desk"', 'id="bentoMoonPhase"', 'id="bentoSkyList"',
                   "Lesson of the day", "Mission spotlight", "/learning-hub?lesson="):
        assert marker in html, marker
