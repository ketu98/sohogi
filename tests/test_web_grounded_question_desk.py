import re
import json
from pathlib import Path
from unittest.mock import patch

from app.services.web_grounded_answers import (
    WebGroundedAnswerService,
    WebGroundedSettings,
)


class LocalStub:
    def search(self, question, limit=7):
        return [
            {
                "id": "advanced:stellar",
                "title": "Stellar Physics",
                "entity_type": "advanced lesson",
                "route": "/advanced-space-academy#stellar",
                "score": 12.0,
            }
        ]

    def answer(self, question, use_ai=False):
        return {
            "question": question,
            "answer": "Local fallback.",
            "answer_mode": "local",
            "confidence": "low",
            "confidence_note": "Local only.",
            "resources": {"sohogi": [], "official": [], "research": [], "videos": []},
            "matched_records": [],
            "disclaimer": "Local.",
        }


def service(api_key="test-key", youtube_key=""):
    return WebGroundedAnswerService(
        local_question_service=LocalStub(),
        settings=WebGroundedSettings(
            gemini_api_key=api_key,
            gemini_model="gemini-test",
            youtube_api_key=youtube_key,
            timeout_seconds=10,
        ),
    )


def grounded_payload():
    return {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": (
                                "Direct answer:\nThe Sun is white in space.\n\n"
                                "Why:\nIt emits visible wavelengths broadly.\n\n"
                                "Important nuance:\nAtmospheric scattering changes its appearance.\n\n"
                                "Confidence:\nHigh — multiple primary sources agree."
                            )
                        }
                    ]
                },
                "groundingMetadata": {
                    "webSearchQueries": [
                        "NASA Sun color white spectrum"
                    ],
                    "groundingChunks": [
                        {
                            "web": {
                                "uri": "https://science.nasa.gov/sun/",
                                "title": "NASA Sun"
                            }
                        },
                        {
                            "web": {
                                "uri": "https://example.org/astronomy",
                                "title": "Astronomy article"
                            }
                        }
                    ],
                    "groundingSupports": [
                        {
                            "segment": {
                                "text": "The Sun is white in space.",
                                "startIndex": 0,
                                "endIndex": 26
                            },
                            "groundingChunkIndices": [0]
                        }
                    ]
                }
            }
        ]
    }


def test_grounded_answer_uses_sources_and_queries():
    instance = service()

    with patch.object(
        instance,
        "_request_json",
        return_value=grounded_payload(),
    ):
        result = instance.answer(
            "What colour is the Sun in space?",
            include_videos=False,
        )

    assert result["web_grounding_used"] is True
    assert "white in space" in result["answer"]
    assert result["search_queries"]
    assert len(result["grounding_sources"]) == 2
    assert result["grounding_sources"][0]["authoritative"] is True
    assert result["citation_supports"][0]["source_indices"] == [1]


def test_missing_api_key_refuses_to_guess():
    result = service(api_key="").answer(
        "What colour is the Sun?",
        include_videos=False,
    )

    assert result["answer_mode"] == "web grounding not configured"
    assert result["confidence"] == "low"
    assert "not configured" in result["answer"].lower()


def test_web_can_be_explicitly_disabled():
    result = service().answer(
        "What is a rocket?",
        search_web=False,
        include_videos=False,
    )

    assert result["answer_mode"] == "local"
    assert result["web_grounding_used"] is False


def test_source_list_is_capped_at_ten():
    payload = grounded_payload()
    payload["candidates"][0]["groundingMetadata"]["groundingChunks"] = [
        {
            "web": {
                "uri": f"https://example{i}.org",
                "title": f"Source {i}",
            }
        }
        for i in range(15)
    ]

    instance = service()
    with patch.object(
        instance,
        "_request_json",
        return_value=payload,
    ):
        result = instance.answer(
            "Question",
            include_videos=False,
        )

    assert len(result["grounding_sources"]) == 10


def test_question_desk_assets_use_v11_version():
    root = Path(__file__).resolve().parents[1]
    template = (
        root / "app/templates/space-question-desk.html"
    ).read_text(encoding="utf-8")

    assert re.search(r"space-question-desk\.css\?v=1\.1\.\d+", template)
    assert re.search(r"space-question-desk\.js\?v=1\.1\.\d+", template)
    assert "FREE LOCAL WEB RESEARCH" in template
