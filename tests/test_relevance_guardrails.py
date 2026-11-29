from pathlib import Path

from app.services.local_research import (
    LocalResearchService,
    LocalResearchSettings,
)


class LocalStub:
    def search(self, question, limit=7):
        return [
            {
                "id": "wrong:space-weather",
                "title": "What is space weather?",
                "entity_type": "beginner lesson",
                "route": "/learning-hub",
                "score": 999,
            }
        ]

    def answer(self, question, use_ai=False):
        return {}


def service():
    return LocalResearchService(
        local_question_service=LocalStub(),
        settings=LocalResearchSettings(
            ollama_url="http://127.0.0.1:11434",
            ollama_model="qwen3:4b",
            search_results=10,
            pages_to_read=6,
            page_character_limit=7000,
            timeout_seconds=300,
        ),
    )


def test_sun_color_rejects_unrelated_wikipedia_pages():
    instance = service()
    question = "What colour is the Sun in space, and why?"

    unrelated = {
        "title": "Wikipedia — City and Colour",
        "url": "https://en.wikipedia.org/wiki/City_and_Colour",
        "snippet": "City and Colour is a musical act.",
        "content": "City and Colour is a musical act.",
        "authoritative": False,
    }
    relevant = {
        "title": "Wikipedia — Sun",
        "url": "https://en.wikipedia.org/wiki/Sun",
        "snippet": "The Sun is a star that emits visible light.",
        "content": "The Sun appears white from space and emits a broad spectrum.",
        "authoritative": False,
    }

    assert instance._is_relevant_source(unrelated, question) is False
    assert instance._is_relevant_source(relevant, question) is True


def test_model_prompt_does_not_include_local_sohogi_matches():
    instance = service()
    prompt = instance._evidence_prompt(
        "What colour is the Sun in space, and why?",
        [{
            "index": 1,
            "title": "NASA Sun",
            "url": "https://science.nasa.gov/sun/",
            "authoritative": True,
            "content": "The Sun emits a broad visible spectrum.",
        }],
        LocalStub().search("anything"),
    )

    assert "What is space weather?" not in prompt
    assert "RELATED LOCAL SOHOGI RECORDS" not in prompt
    assert "Never mention Sohogi records" in prompt


def test_search_queries_are_subject_focused():
    queries = service()._search_queries(
        "What colour is the Sun in space, and why?"
    )

    assert any('"sun"' in query for query in queries)
    assert any("color" in query for query in queries)


def test_assets_are_v115():
    root = Path(__file__).resolve().parents[1]
    html = (
        root / "app/templates/space-question-desk.html"
    ).read_text(encoding="utf-8")

    assert "space-question-desk.css?v=1.1.5" in html
    assert "space-question-desk.js?v=1.1.5" in html
