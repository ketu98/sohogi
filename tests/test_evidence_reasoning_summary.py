from pathlib import Path
from unittest.mock import patch

from app.services.local_research import (
    LocalResearchService,
    LocalResearchSettings,
)


class LocalStub:
    def search(self, question, limit=7):
        return []

    def answer(self, question, use_ai=False):
        return {
            "question": question,
            "answer": "Local",
            "answer_mode": "local",
            "confidence": "low",
            "confidence_note": "Local",
            "resources": {"sohogi": [], "official": [], "research": [], "videos": []},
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
            timeout_seconds=300,
        ),
    )


def test_final_result_contains_reasoning_summary_list():
    instance = service()
    evidence = [{
        "index": 1,
        "title": "NASA",
        "url": "https://science.nasa.gov/sun/",
        "snippet": "Solar evidence",
        "content": "The Sun emits visible wavelengths.",
        "authoritative": True,
        "source_type": "Authoritative / primary",
        "read_success": True,
    }]
    model = {
        "direct_answer": "The Sun appears white in space [1].",
        "explanation": "Its visible emission is broad [1].",
        "important_nuance": "Atmospheric scattering changes appearance.",
        "reasoning_summary": [
            "The question asks for intrinsic colour.",
            "The NASA evidence directly addresses solar emission.",
        ],
        "confidence": "medium",
        "confidence_reason": "One authoritative source.",
        "key_points": ["Broad visible emission [1]."],
    }

    result = instance._build_final_result(
        question="What colour is the Sun?",
        result=model,
        evidence=evidence,
        local_matches=[],
        local_resources=[],
        include_videos=False,
    )

    assert isinstance(result["reasoning_summary"], list)
    assert len(result["reasoning_summary"]) == 2


def test_ollama_payload_disables_raw_thinking():
    root = Path(__file__).resolve().parents[1]
    source = (
        root / "app/services/local_research.py"
    ).read_text(encoding="utf-8")

    assert '"think": False' in source
    assert '"format": response_schema' in source


def test_frontend_renders_reasoning_list():
    root = Path(__file__).resolve().parents[1]
    js = (
        root / "app/static/space-question-desk.js"
    ).read_text(encoding="utf-8")

    assert "renderReasoningSummary" in js
    assert "private scratchpad" in js


def test_assets_use_v114():
    root = Path(__file__).resolve().parents[1]
    html = (
        root / "app/templates/space-question-desk.html"
    ).read_text(encoding="utf-8")

    assert "space-question-desk.css?v=1.1.5" in html
    assert "space-question-desk.js?v=1.1.5" in html
