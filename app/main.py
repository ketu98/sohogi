"""Sohogi Space: the FastAPI application.

The app is assembled from routers, each owning one area:
  pages          every HTML page (rendered with the shared layout in templates/base.html)
  knowledge_api  missions, agencies, organizations, rockets, spacecraft, learning content
  sky_api        live astronomy: planets, Moon, stars, local sky, asteroids
  ask_space      the web-researched question desk
  system         health check and research diagnostics
Shared services live in app/core.py.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import APP_NAME, APP_VERSION, STATIC_DIR
import os

from app import core
from app.routers import ask_space, knowledge_api, media, pages, sky_api, system

app = FastAPI(
    title=f"{APP_NAME} API",
    version=APP_VERSION,
    description="Interactive space learning: 3D Solar System, Earth and Moon, the local sky, "
    "a global mission database and web-researched answers.",
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

for router in (pages.router, media.router, knowledge_api.router, sky_api.router, ask_space.router, system.router):
    app.include_router(router)


@app.on_event("startup")
def _warm_media() -> None:
    # Fetch pictures in the background so pages never wait on Wikipedia. Off in tests.
    if os.environ.get("SOHOGI_MEDIA", "on").lower() not in {"off", "0", "false"}:
        core.media.warm_in_background()
