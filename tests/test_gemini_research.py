import io
import json
from urllib.error import HTTPError
from unittest.mock import patch

import pytest

from app.services.local_research import (
    LocalResearchError,
    LocalResearchService,
    LocalResearchSettings,
)


def gemini_service():
    return LocalResearchService(
        local_question_service=None,
        settings=LocalResearchSettings(
            ollama_url="http://127.0.0.1:11434",
            ollama_model="qwen3:4b",
            search_results=10,
            pages_to_read=6,
            page_character_limit=7000,
            timeout_seconds=20,
            gemini_api_key="test-key",
            gemini_model="gemini-flash-latest",
        ),
    )


EVIDENCE = [
    {
        "index": 1,
        "title": "NASA source",
        "url": "https://science.nasa.gov/sun/",
        "content": "The Sun emits visible light.",
        "authoritative": True,
    }
]

ANSWER = {
    "direct_answer": "The Sun emits visible light [1].",
    "explanation": "Explained [1].",
    "important_nuance": "None.",
    "reasoning_summary": ["Checked [1].", "Matched [1]."],
    "confidence": "high",
    "confidence_reason": "Authoritative source.",
    "key_points": ["Visible light [1]"],
}


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_status_reports_gemini_ready_without_ollama():
    status = gemini_service().status()
    assert status["ollama_ready"] and status["model_ready"]
    assert status["provider"] == "Free Search + Gemini"


def test_model_answer_uses_gemini_and_skips_thought_parts():
    body = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": "thinking...", "thought": True},
                        {"text": json.dumps(ANSWER)},
                    ]
                }
            }
        ]
    }
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["key"] = request.get_header("X-goog-api-key")
        return FakeResponse(json.dumps(body).encode())

    with patch("app.services.local_research.urlopen", fake_urlopen):
        result = gemini_service()._model_answer("Does the Sun emit light?", EVIDENCE, [])

    assert result["confidence"] == "high"
    assert "gemini-flash-latest:generateContent" in captured["url"]
    assert captured["key"] == "test-key"


def test_rate_limit_gives_friendly_message():
    def fake_urlopen(request, timeout):
        raise HTTPError(request.full_url, 429, "Too Many Requests", {}, io.BytesIO(b"{}"))

    with patch("app.services.local_research.urlopen", fake_urlopen):
        with pytest.raises(LocalResearchError, match="free question limit"):
            gemini_service()._model_answer("Q?", EVIDENCE, [])
