"""Pictures: /media/{kind}/{id} redirects to the subject's freely licensed Wikimedia image."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse

from app import core
from app.services.media import KINDS

router = APIRouter(tags=["media"])


def _record(kind: str, entity_id: str) -> dict:
    if kind not in KINDS or not core.media.known(kind, entity_id):
        raise HTTPException(status_code=404, detail="Unknown subject")
    record = core.media.lookup(kind, entity_id)
    if not record:
        raise HTTPException(status_code=404, detail="No freely licensed image found", headers={"Cache-Control": "public, max-age=3600"})
    return record


@router.get("/media/{kind}/{entity_id}")
def media_image(kind: str, entity_id: str):
    record = _record(kind, entity_id)
    return RedirectResponse(record["image"], status_code=302, headers={"Cache-Control": "public, max-age=86400"})


@router.get("/media/{kind}/{entity_id}/credit")
def media_credit(kind: str, entity_id: str):
    record = _record(kind, entity_id)
    return RedirectResponse(record["credit_url"], status_code=302)


@router.get("/api/media/{kind}/{entity_id}")
def media_info(kind: str, entity_id: str):
    return _record(kind, entity_id)


@router.get("/api/media-status")
def media_status():
    return core.media.stats()
