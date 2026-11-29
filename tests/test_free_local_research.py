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


def evidence():
    return [
        {
            "index": 1,
            "title": "NASA source",
            "url": "https://science.nasa.gov/sun/",
            "snippet": "The Sun emits light.",
            "content": "The Sun emits visible wavelengths broadly.",
            "score": 50,
            "authoritative": True,
            "source_type": "Authoritative / primary",
            "read_success": True,
        },
        {
            "index": 2,
            "title": "University source",
            "url": "https://example.edu/sun",
            "snippet": "Atmospheric scattering.",
            "content": "Atmospheric scattering changes apparent colour.",
            "score": 30,
            "authoritative": False,
            "source_type": "Web source",
            "read_success": True,
        },
    ]


def test_local_research_builds_cited_answer():
    instance = service()
    model_result = {
        "direct_answer": "The Sun is white in space [1].",
        "explanation": "Atmospheric scattering changes its appearance [2].",
        "important_nuance": "Perception varies.",
        "confidence": "high",
        "confidence_reason": "Two sources agree.",
        "key_points": ["Broad visible emission [1]."],
    }

    with patch.object(
        instance,
        "collect_evidence",
        return_value=evidence(),
    ), patch.object(
        instance,
        "_model_answer",
        return_value=model_result,
    ):
        result = instance.answer(
            "What colour is the Sun?",
            include_videos=False,
        )

    assert result["web_grounding_used"] is True
    assert "white in space [1]" in result["answer"]
    assert len(result["grounding_sources"]) == 2
    assert result["answer_mode"].startswith("Free web search")


def test_invalid_citation_is_rejected():
    instance = service()
    answer = {
        "direct_answer": "Claim [9]",
        "explanation": "",
        "important_nuance": "",
        "confidence": "high",
        "confidence_reason": "",
        "key_points": [],
    }

    try:
        instance._validate_citations(answer, 2)
        assert False, "Expected invalid citation failure"
    except Exception:
        pass


def test_missing_citations_reduce_confidence():
    instance = service()
    answer = {
        "direct_answer": "Claim",
        "explanation": "",
        "important_nuance": "",
        "confidence": "high",
        "confidence_reason": "",
        "key_points": [],
    }

    instance._validate_citations(answer, 2)
    assert answer["confidence"] == "low"


def test_search_disabled_uses_local_mode():
    result = service().answer(
        "Question",
        search_web=False,
        include_videos=False,
    )
    assert result["answer_mode"] == "local"
