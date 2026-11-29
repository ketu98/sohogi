"""Shared building blocks: the service instances, the page renderer and small helpers.

Every router imports what it needs from here, so each service is created exactly once.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import HTTPException, Request
from fastapi.templating import Jinja2Templates

from app.config import APP_NAME, APP_VERSION, AUTHOR, AUTHOR_URL, COPYRIGHT_START, TEMPLATE_DIR
from app.services.advanced_learning import AdvancedLearningService
from app.services.astronomy import AstronomyService
from app.services.knowledge import SpaceKnowledgeService
from app.services.knowledge_graph import KnowledgeGraphService
from app.services.launch_systems import LaunchSystemsService
from app.services.learning import LearningService
from app.services.connections import ConnectionsService
from app.services.local_research import LocalResearchService
from app.services.media import MediaService
from app.services.organizations import OrganizationService
from app.services.space_data import SpaceDataService
from app.services.space_questions import SpaceQuestionService
from app.services.spacecraft import SpacecraftService

DATA_DIR = Path(__file__).parent / "data"

# ---------------------------------------------------------------- services
astronomy = AstronomyService()
space_data = SpaceDataService()
knowledge = SpaceKnowledgeService(DATA_DIR / "space_knowledge.json")
launch_systems = LaunchSystemsService(DATA_DIR)
spacecraft = SpacecraftService(DATA_DIR)
organizations = OrganizationService(DATA_DIR)
knowledge_graph = KnowledgeGraphService(DATA_DIR, organizations)
learning = LearningService(DATA_DIR / "learning_topics.json")
advanced_learning = AdvancedLearningService(DATA_DIR / "advanced_learning_modules.json")
space_questions = SpaceQuestionService(
    advanced_learning_service=advanced_learning,
    learning_service=learning,
    knowledge_service=knowledge,
    launch_systems_service=launch_systems,
    spacecraft_service=spacecraft,
    organization_service=organizations,
)
research = LocalResearchService(local_question_service=space_questions)
connections = ConnectionsService(DATA_DIR, knowledge, launch_systems, organizations)
media = MediaService(Path(__file__).resolve().parent.parent / "cache" / "media.json")


def _register_media() -> None:
    for item in knowledge.missions():
        media.register("mission", item["id"], item["name"], item.get("wikipedia"))
    for item in launch_systems.launch_vehicles():
        media.register("rocket", item["id"], item["name"], item.get("wikipedia"))
    for item in launch_systems.engines():
        media.register("engine", item["id"], item["name"], item.get("wikipedia"))
    for item in spacecraft.spacecraft():
        media.register("spacecraft", item["id"], item["name"], item.get("wikipedia"))
    for item in organizations.organizations():
        media.register("organization", item["id"], item["name"], item.get("wikipedia"))
    for item in knowledge.agencies():
        media.register("agency", item["id"], item["name"], item.get("wikipedia"))


_register_media()

# ---------------------------------------------------------------- pages
templates = Jinja2Templates(directory=TEMPLATE_DIR)
templates.env.globals.update(
    app_name=APP_NAME,
    app_version=APP_VERSION,
    entity_link=connections.entity,
    author=AUTHOR,
    author_url=AUTHOR_URL,
    copyright_years=f"{COPYRIGHT_START}–{datetime.now().year}" if datetime.now().year > COPYRIGHT_START else str(COPYRIGHT_START),
)

# Bottom tab bar on phones. "match" lists the URL prefixes that light up each tab.
MOBILE_TABS: list[dict[str, Any]] = [
    {"label": "Home", "href": "/", "icon": "home", "match": ["/"]},
    {"label": "Explore", "href": "/solar-system-view", "icon": "orbit",
     "match": ["/solar-system-view", "/earth-view", "/moon-view", "/local-sky-view", "/stars-view"]},
    {"label": "Learn", "href": "/learning-hub", "icon": "book", "match": ["/learning-hub", "/advanced-space-academy"]},
    {"label": "Database", "href": "/missions-view", "icon": "rocket",
     "match": ["/missions-view", "/agencies-view", "/organizations-view", "/launch-vehicles-view", "/engines-view",
               "/spacecraft-view", "/knowledge-graph-view", "/country-ecosystems-view"]},
    {"label": "Ask", "href": "/space-question-desk", "icon": "spark", "match": ["/space-question-desk"]},
]

# Main navigation, shown on every page. "match" lists the URL prefixes that light up each item.
NAVIGATION: list[dict[str, Any]] = [
    {"label": "Command Center", "href": "/", "match": ["/"]},
    {
        "label": "Explore",
        "children": [
            {"label": "3D Solar System", "href": "/solar-system-view", "hint": "Planets in real positions"},
            {"label": "3D Earth", "href": "/earth-view", "hint": "Day, night and orbit"},
            {"label": "3D Moon", "href": "/moon-view", "hint": "Live phase and geometry"},
            {"label": "Local Sky", "href": "/local-sky-view", "hint": "What's above you tonight"},
            {"label": "Stars", "href": "/stars-view", "hint": "Search the star catalogue"},
        ],
    },
    {
        "label": "Learn",
        "children": [
            {"label": "Learn Space", "href": "/learning-hub", "hint": "Illustrated beginner topics"},
            {"label": "Space Academy", "href": "/advanced-space-academy", "hint": "Deep multi-chapter courses"},
        ],
    },
    {
        "label": "Database",
        "children": [
            {"label": "Missions", "href": "/missions-view", "hint": "From Sputnik to the next frontier"},
            {"label": "Space Agencies", "href": "/agencies-view", "hint": "Who explores space"},
            {"label": "Organizations", "href": "/organizations-view", "hint": "Companies, labs and partners"},
            {"label": "Launch Vehicles", "href": "/launch-vehicles-view", "hint": "Rockets of the world"},
            {"label": "Rocket Engines", "href": "/engines-view", "hint": "What powers them"},
            {"label": "Spacecraft", "href": "/spacecraft-view", "hint": "Capsules, landers and probes"},
            {"label": "Knowledge Graph", "href": "/knowledge-graph-view", "hint": "How it all connects"},
            {"label": "Country Ecosystems", "href": "/country-ecosystems-view", "hint": "Space power by country"},
        ],
    },
    {"label": "Ask Space", "href": "/space-question-desk", "match": ["/space-question-desk"], "cta": True},
]


def _is_active(item: dict[str, Any], path: str) -> bool:
    if "children" in item:
        return any(_is_active(child, path) for child in item["children"])
    href = item["href"]
    return path == "/" if href == "/" else path == href or path.startswith(href + "/")


def _mobile_tabs(path: str) -> list[dict[str, Any]]:
    def on(tab: dict[str, Any]) -> bool:
        return any(path == "/" if m == "/" else path == m or path.startswith(m + "/") for m in tab["match"])
    return [{**tab, "active": on(tab)} for tab in MOBILE_TABS]


def render(request: Request, template: str, **context: Any):
    """Render a page with the shared navigation and the current path marked active."""
    path = request.url.path
    navigation = [
        {
            **item,
            "active": _is_active(item, path),
            "children": [
                {**child, "active": _is_active(child, path)}
                for child in item.get("children", [])
            ],
        }
        for item in NAVIGATION
    ]
    return templates.TemplateResponse(
        request=request,
        name=template,
        context={"navigation": navigation, "mobile_tabs": _mobile_tabs(path), "current_path": path, **context},
    )


# ---------------------------------------------------------------- helpers
def parse_datetime(value: str) -> datetime:
    """Parse an ISO-8601 datetime that must carry a timezone offset."""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Use an ISO-8601 datetime with a timezone offset.") from exc
    if parsed.tzinfo is None:
        raise HTTPException(status_code=400, detail="Datetime must include a timezone offset.")
    return parsed


def found(record: Any, what: str) -> Any:
    """Return the record, or raise a 404 naming what was missing."""
    if not record:
        raise HTTPException(status_code=404, detail=f"{what} not found.")
    return record
