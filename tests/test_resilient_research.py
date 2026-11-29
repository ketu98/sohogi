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


def test_snippets_are_usable_when_pages_cannot_be_read():
    instance = service()
    results = [
        {
            "title": "NASA result",
            "url": "https://science.nasa.gov/sun/",
            "snippet": (
                "The Sun emits energy across the visible spectrum and "
                "appears white when observed outside Earth's atmosphere."
            ),
            "score": 50,
            "authoritative": True,
        }
    ]

    with patch.object(
        instance,
        "search",
        return_value=results,
    ), patch.object(
        instance,
        "_read_page",
        return_value={
            **results[0],
            "content": results[0]["snippet"],
            "read_success": False,
        },
    ), patch.object(
        instance,
        "_duckduckgo_instant_answer",
        return_value=[],
    ), patch.object(
        instance,
        "_wikipedia_search",
        return_value=[],
    ):
        evidence, stats = instance.collect_resilient_evidence(
            "What colour is the Sun?"
        )

    assert len(evidence) == 1
    assert evidence[0]["content"]
    assert stats["usable_sources"] == 1


def test_wikipedia_can_supply_fallback_evidence():
    instance = service()
    wiki = [
        {
            "title": "Wikipedia — Sun",
            "url": "https://en.wikipedia.org/wiki/Sun",
            "snippet": "The Sun is the star at the centre of the Solar System.",
            "content": "The Sun is the star at the centre of the Solar System.",
            "score": 16,
            "authoritative": False,
            "source_type": "Reference overview",
            "read_success": True,
            "evidence_origin": "wikipedia_api",
        }
    ]

    with patch.object(
        instance,
        "search",
        return_value=[],
    ), patch.object(
        instance,
        "_duckduckgo_instant_answer",
        return_value=[],
    ), patch.object(
        instance,
        "_wikipedia_search",
        return_value=wiki,
    ):
        evidence, stats = instance.collect_resilient_evidence(
            "What is the Sun?"
        )

    assert len(evidence) == 1
    assert stats["wikipedia_extracts"] == 1


def test_stream_does_not_stop_with_one_usable_source():
    instance = service()
    evidence = [
        {
            "index": 1,
            "title": "NASA",
            "url": "https://science.nasa.gov/sun/",
            "snippet": "Evidence",
            "content": "The Sun emits a broad visible spectrum.",
            "score": 50,
            "authoritative": True,
            "source_type": "Authoritative search snippet",
            "read_success": False,
        }
    ]
    stats = {
        "search_results": 1,
        "full_pages": 0,
        "instant_answers": 0,
        "wikipedia_extracts": 0,
        "snippet_sources": 1,
        "usable_sources": 1,
    }
    model = {
        "direct_answer": "The Sun appears white in space [1].",
        "explanation": "Its visible emission is broad [1].",
        "important_nuance": "Atmospheric effects alter appearance.",
        "reasoning_summary": "The available NASA snippet directly supports the answer.",
        "confidence": "medium",
        "confidence_reason": "One authoritative source was available.",
        "key_points": ["Broad visible emission [1]."],
    }

    with patch.object(
        instance,
        "collect_resilient_evidence",
        return_value=(evidence, stats),
    ), patch.object(
        instance,
        "_model_answer",
        return_value=model,
    ):
        events = list(
            instance.stream_answer(
                "What colour is the Sun?",
                include_videos=False,
            )
        )

    assert events[-1]["type"] == "complete"
    assert "white in space" in events[-1]["result"]["answer"]
