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


def test_stalled_web_search_is_skipped_quickly():
    import time
    from dataclasses import replace

    service = gemini_service()
    service.settings = replace(service.settings, web_timeout_seconds=1)

    def stalled(query):
        time.sleep(8)
        return [{"title": "late", "url": "https://example.org", "snippet": "late"}]

    started = time.monotonic()
    with patch.object(service, "_duckduckgo_html_search", stalled):
        results = service.search("What is a black hole?")
    assert results == []
    assert time.monotonic() - started < 4


LITE_HTML = """
<table>
<tr><td>1.&nbsp;</td><td><a rel="nofollow" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fscience.nasa.gov%2Funiverse%2Fblack-holes%2F&amp;rut=x" class='result-link'>Black Holes - NASA Science</a></td></tr>
<tr><td>&nbsp;</td><td class='result-snippet'>A black hole is an astronomical object with gravity so strong nothing escapes.</td></tr>
</table>
"""


def test_duckduckgo_lite_fallback_when_main_page_refuses():
    service = gemini_service()
    pages = {"https://html.duckduckgo.com/html/": "", "https://lite.duckduckgo.com/lite/": LITE_HTML}
    with patch.object(service, "_duckduckgo_fetch", lambda url, payload: pages[url]):
        results = service._duckduckgo_html_search("black hole")
    assert results[0]["url"] == "https://science.nasa.gov/universe/black-holes/"
    assert "nothing escapes" in results[0]["snippet"]


def test_wikipedia_uses_descriptive_user_agent():
    agents = []

    def fake_urlopen(request, timeout):
        agents.append(request.get_header("User-agent"))
        return FakeResponse(json.dumps({"query": {"search": []}}).encode())

    with patch("app.services.local_research.urlopen", fake_urlopen):
        gemini_service()._wikipedia_search("What is a black hole?")
    assert agents and agents[0].startswith("SohogiSpace/")
    assert "Mozilla" not in agents[0]


def test_busy_model_falls_back_to_backup_model():
    body = {"candidates": [{"content": {"parts": [{"text": json.dumps(ANSWER)}]}}]}
    called = []

    def fake_urlopen(request, timeout):
        called.append(request.full_url.split("/models/")[1].split(":")[0])
        if "gemini-flash-latest" in request.full_url:
            raise HTTPError(request.full_url, 503, "Unavailable", {}, io.BytesIO(b'{"error": "busy"}'))
        return FakeResponse(json.dumps(body).encode())

    with patch("app.services.local_research.urlopen", fake_urlopen), patch("time.sleep"):
        result = gemini_service()._model_answer("Does the Sun emit light?", EVIDENCE, [])

    assert result["confidence"] == "high"
    assert called == ["gemini-flash-latest", "gemini-flash-latest", "gemini-flash-lite-latest"]
