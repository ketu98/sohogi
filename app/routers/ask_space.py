"""Ask Space: web-researched answers, streamed live to the page, with a per-visitor hourly limit."""
from __future__ import annotations

import json
import os
import time

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app import core
from app.models import SpaceQuestionRequest
from app.services.local_research import LocalResearchError

router = APIRouter(tags=["ask space"])

# Ask Space can be switched off on a deployment without an AI model: SOHOGI_ASK_SPACE=off
ASK_SPACE_ENABLED = os.getenv("SOHOGI_ASK_SPACE", "on").lower() not in ("off", "0", "false", "no")
ASK_SPACE_OFF_MESSAGE = "Ask Space is coming soon to the online version. Everything else on Sohogi is live."
# Questions per visitor per hour (0 = no limit), so one visitor can't use up the shared model.
ASK_LIMIT_PER_HOUR = int(os.getenv("SOHOGI_ASK_LIMIT_PER_HOUR", "0") or 0)
ASK_LIMIT_MESSAGE = "You've reached this hour's limit for Ask Space questions. Please try again a little later."

_recent_questions: dict[str, list[float]] = {}


def _visitor(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    return (forwarded or (request.client.host if request.client else "?")).split(",")[0].strip()


def _allowed(request: Request) -> bool:
    if ASK_LIMIT_PER_HOUR <= 0:
        return True
    visitor, now = _visitor(request), time.time()
    recent = [t for t in _recent_questions.get(visitor, []) if now - t < 3600]
    if len(recent) >= ASK_LIMIT_PER_HOUR:
        _recent_questions[visitor] = recent
        return False
    _recent_questions[visitor] = recent + [now]
    return True


@router.post("/space-question")
def space_question(payload: SpaceQuestionRequest, request: Request):
    if not ASK_SPACE_ENABLED:
        raise HTTPException(status_code=503, detail=ASK_SPACE_OFF_MESSAGE)
    if not _allowed(request):
        raise HTTPException(status_code=429, detail=ASK_LIMIT_MESSAGE)
    try:
        return core.research.answer(
            payload.question,
            search_web=payload.search_web,
            include_videos=payload.include_videos,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LocalResearchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/space-question-stream")
def space_question_stream(payload: SpaceQuestionRequest, request: Request):
    """Stream research progress as newline-delimited JSON events, ending with the answer."""
    allowed = ASK_SPACE_ENABLED and _allowed(request)

    def line(event: dict) -> str:
        return json.dumps(event, ensure_ascii=False) + "\n"

    def generate():
        if not allowed:
            yield line({"type": "error", "message": ASK_LIMIT_MESSAGE if ASK_SPACE_ENABLED else ASK_SPACE_OFF_MESSAGE})
            return
        try:
            for event in core.research.stream_answer(
                payload.question,
                search_web=payload.search_web,
                include_videos=payload.include_videos,
            ):
                yield line(event)
        except (ValueError, LocalResearchError) as exc:
            yield line({"type": "error", "message": str(exc)})
        except Exception as exc:  # never leave the page hanging on an unexpected failure
            yield line({"type": "error", "message": f"Unexpected research error: {type(exc).__name__}: {exc}"})

    return StreamingResponse(
        generate(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/space-question-provider-status")
def space_question_provider_status():
    if not ASK_SPACE_ENABLED:
        return {"disabled": True, "message": ASK_SPACE_OFF_MESSAGE, "ollama_ready": False, "model_ready": False}
    return core.research.status()
