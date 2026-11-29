import json
from pathlib import Path
from unittest.mock import patch

from app.services.local_research import (
    LocalResearchService,
    LocalResearchSettings,
)


class LocalStub:
    def search(self, question, limit=7):
        return [
            {
                "id": "lesson:test",
                "title": "Test Lesson",
                "entity_type": "advanced lesson",
                "route": "/advanced-space-academy",
                "score": 10,
            }
        ]

    def answer(self, question, use_ai=False):
        return {
            "question": question,
            "answer": "Local answer",
            "answer_mode": "local",
            "confidence": "low",
            "confidence_note": "Local",
            "resources": {
                "sohogi": [],
                "official": [],
                "research": [],
                "videos": [],
            },
            "matched_records": [],
            "disclaimer": "Local",
        }


def service():
    return LocalResearchService(
        local_question_service=LocalStub(),
        settings=LocalResearchSettings(
            ollama_url="http://127.0.0.1:11434",
            ollama_model="qwen3:4b",
            search_results=10,
            pages_to_read=6,
            page_character_limit=7000,
            timeout_seconds=20,
        ),
    )


def search_results():
    return [
        {
            "title": "NASA Sun",
            "url": "https://science.nasa.gov/sun/",
            "snippet": "NASA Sun information.",
            "score": 50,
            "authoritative": True,
        },
        {
            "title": "University Sun",
            "url": "https://example.edu/sun",
            "snippet": "University information.",
            "score": 30,
            "authoritative": False,
        },
    ]


def read_page(source):
    return {
        **source,
        "content": source["snippet"],
        "read_success": True,
    }


def model_result():
    return {
        "direct_answer": "The Sun appears white in space [1].",
        "explanation": "Atmospheric scattering changes its appearance [2].",
        "important_nuance": "Human perception varies.",
        "reasoning_summary": (
            "The answer follows from broad solar emission and atmospheric "
            "scattering evidence in the two displayed sources."
        ),
        "confidence": "high",
        "confidence_reason": "The sources agree.",
        "key_points": ["Broad visible emission [1]."],
    }


def test_stream_emits_research_events_and_complete_result():
    instance = service()

    resilient_evidence = [
        {
            **read_page(item),
            "index": index,
            "source_type": (
                "Authoritative / primary"
                if item["authoritative"]
                else "Web source"
            ),
        }
        for index, item in enumerate(search_results(), start=1)
    ]
    statistics = {
        "search_results": 2,
        "full_pages": 2,
        "instant_answers": 0,
        "wikipedia_extracts": 0,
        "snippet_sources": 0,
        "usable_sources": 2,
    }

    with patch.object(
        instance,
        "collect_resilient_evidence",
        return_value=(resilient_evidence, statistics),
    ), patch.object(
        instance,
        "_model_answer",
        return_value=model_result(),
    ):
        events = list(
            instance.stream_answer(
                "What colour is the Sun?",
                include_videos=False,
            )
        )

    types = [event["type"] for event in events]
    assert "status" in types
    assert "source" in types
    assert "model_note" in types
    assert "reasoning_summary" in types
    assert types[-1] == "complete"

    result = events[-1]["result"]
    assert "white in space" in result["answer"]
    assert "reasoning_summary" in result
    assert len(result["grounding_sources"]) == 2


def test_streaming_endpoint_is_registered():
    root = Path(__file__).resolve().parents[1]
    main = (root / "app/main.py").read_text(encoding="utf-8")
    assert '@app.post("/space-question-stream")' in main
    assert "StreamingResponse" in main


def test_frontend_uses_stream_endpoint():
    root = Path(__file__).resolve().parents[1]
    js = (
        root / "app/static/space-question-desk.js"
    ).read_text(encoding="utf-8")
    assert 'fetch("/space-question-stream"' in js
    assert "Model analysis notes" in js
    assert "hidden chain-of-thought" in js


def test_assets_are_cache_busted():
    root = Path(__file__).resolve().parents[1]
    html = (
        root / "app/templates/space-question-desk.html"
    ).read_text(encoding="utf-8")
    assert "space-question-desk.css?v=1.1.5" in html
    assert "space-question-desk.js?v=1.1.5" in html
