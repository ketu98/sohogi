from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
import json
import os

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import (
    APP_NAME,
    APP_VERSION,
    OUTPUT_DIR,
    STATIC_DIR,
    TEMPLATE_DIR,
)
from app.models import (
    SkyRequest,
    SkyResponse,
    SpaceQuestionRequest,
    VisibleObject,
)
from app.services.astronomy import AstronomyService
from app.services.space_data import SpaceDataService
from app.services.knowledge import SpaceKnowledgeService
from app.services.launch_systems import LaunchSystemsService
from app.services.spacecraft import SpacecraftService
from app.services.organizations import OrganizationService
from app.services.knowledge_graph import KnowledgeGraphService
from app.services.learning import LearningService
from app.services.advanced_learning import AdvancedLearningService
from app.services.space_questions import SpaceQuestionService
from app.services.local_research import (
    LocalResearchError,
    LocalResearchService,
)
from app.sky_engine import generate_sky_chart

app = FastAPI(
    title=f"{APP_NAME} API",
    version=APP_VERSION,
    description=(
        "3D Earth, Moon and Solar System visualisations with V7-compatible "
        "local-sky, star, satellite and asteroid capabilities."
    ),
)

app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static",
)

templates = Jinja2Templates(directory=TEMPLATE_DIR)

astronomy_service = AstronomyService()
space_data_service = SpaceDataService()
knowledge_service = SpaceKnowledgeService(Path(__file__).parent / "data" / "space_knowledge.json")
launch_systems_service = LaunchSystemsService(Path(__file__).parent / "data")
spacecraft_service = SpacecraftService(Path(__file__).parent / "data")
organization_service = OrganizationService(Path(__file__).parent / "data")
knowledge_graph_service = KnowledgeGraphService(Path(__file__).parent / "data", organization_service)
learning_service = LearningService(
    Path(__file__).parent / "data" / "learning_topics.json"
)
advanced_learning_service = AdvancedLearningService(
    Path(__file__).parent / "data" / "advanced_learning_modules.json"
)

space_question_service = SpaceQuestionService(
    advanced_learning_service=advanced_learning_service,
    learning_service=learning_service,
    knowledge_service=knowledge_service,
    launch_systems_service=launch_systems_service,
    spacecraft_service=spacecraft_service,
    organization_service=organization_service,
)

local_research_service = LocalResearchService(
    local_question_service=space_question_service,
)


def parse_datetime(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Use an ISO-8601 datetime with a timezone offset.",
        ) from exc

    if parsed.tzinfo is None:
        raise HTTPException(
            status_code=400,
            detail="Datetime must include a timezone offset.",
        )

    return parsed


@app.get("/")
def home(request: Request):
    featured_ids = [
        "pslv", "gslv-mk-ii", "lvm3", "sslv",
        "falcon-9", "falcon-heavy", "starship",
    ]
    launch_vehicles = [
        vehicle
        for vehicle_id in featured_ids
        if (vehicle := launch_systems_service.launch_vehicle(vehicle_id))
    ]
    return templates.TemplateResponse(
        request=request,
        name="v8-command-center.html",
        context={
            "launch_statistics": launch_systems_service.statistics(),
            "featured_launch_vehicles": launch_vehicles,
            "featured_engines": (
                launch_systems_service.engines(agency_id="isro")[:4]
                + launch_systems_service.engines(agency_id="spacex")[:4]
            ),
            "featured_spacecraft": spacecraft_service.spacecraft(operator_id="spacex"),
            "featured_organizations": organization_service.organizations(featured_only=True)[:12],
            "organization_statistics": organization_service.statistics(),
        },
    )


@app.get("/solar-system-view")
def solar_system_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="v8-solar-system.html",
        context={},
    )


@app.get("/earth-view")
def earth_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="v8-earth.html",
        context={},
    )


@app.get("/moon-view")
def moon_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="v8-moon.html",
        context={},
    )


@app.get("/stars-view")
def stars_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="stars.html",
        context={},
    )


@app.get("/local-sky-view")
def local_sky_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="local-sky.html",
        context={},
    )


@app.get("/agencies-view")
def agencies_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="agencies.html",
        context={"agencies": knowledge_service.agencies(), "facets": knowledge_service.mission_facets(), "metadata": knowledge_service.metadata()},
    )


@app.get("/agencies-view/{agency_id}")
def agency_detail_view(request: Request, agency_id: str):
    agency = knowledge_service.agency(agency_id)
    if not agency:
        raise HTTPException(status_code=404, detail="Space agency not found.")
    return templates.TemplateResponse(
        request=request,
        name="agency-detail.html",
        context={
            "agency": agency,
            "launch_vehicles": launch_systems_service.launch_vehicles(
                agency_id=agency_id
            ),
            "engines": launch_systems_service.engines(
                agency_id=agency_id
            ),
        },
    )






@app.get("/space-knowledge-coverage")
def space_knowledge_coverage():
    facts = space_question_service._facts
    entity_counts: dict[str, int] = {}
    intent_counts: dict[str, int] = {}
    source_publishers: dict[str, int] = {}

    for fact in facts:
        for entity in fact.get("entities", [fact.get("entity", "")]):
            if entity:
                entity_counts[entity] = entity_counts.get(entity, 0) + 1

        for intent in fact.get("intents", []):
            intent_counts[intent] = intent_counts.get(intent, 0) + 1

        for source in fact.get("sources", []):
            publisher = source.get("publisher", "Unknown")
            source_publishers[publisher] = (
                source_publishers.get(publisher, 0) + 1
            )

    return {
        "verified_fact_count": len(facts),
        "entities": dict(
            sorted(
                entity_counts.items(),
                key=lambda item: (-item[1], item[0]),
            )
        ),
        "intents": dict(
            sorted(
                intent_counts.items(),
                key=lambda item: (-item[1], item[0]),
            )
        ),
        "source_publishers": source_publishers,
    }


@app.get("/space-knowledge-audit")
def space_knowledge_audit():
    issues = []

    for fact in space_question_service._facts:
        if not fact.get("sources"):
            issues.append({
                "id": fact.get("id"),
                "issue": "missing_sources",
            })

        if not fact.get("question_patterns"):
            issues.append({
                "id": fact.get("id"),
                "issue": "missing_question_patterns",
            })

        if not fact.get("entities"):
            issues.append({
                "id": fact.get("id"),
                "issue": "missing_entities",
            })

        if not fact.get("intents"):
            issues.append({
                "id": fact.get("id"),
                "issue": "missing_intents",
            })

    return {
        "fact_count": len(space_question_service._facts),
        "issue_count": len(issues),
        "issues": issues,
    }


@app.get("/verified-space-facts")
def verified_space_facts():
    return {
        "count": len(space_question_service._facts),
        "facts": space_question_service._facts,
    }


@app.get("/space-question-desk")
def space_question_desk(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="space-question-desk.html",
        context={},
    )


# On the public web deployment Ask Space can be switched off (no local Ollama there): SOHOGI_ASK_SPACE=off
ASK_SPACE_ENABLED = os.getenv("SOHOGI_ASK_SPACE", "on").lower() not in ("off", "0", "false", "no")
ASK_SPACE_OFF_MESSAGE = "Ask Space is coming soon to the online version. Everything else on Sohogi is live."
# Public deployments: limit questions per visitor per hour (0 = no limit), so one visitor can't tie up the shared model.
ASK_LIMIT_PER_HOUR = int(os.getenv("SOHOGI_ASK_LIMIT_PER_HOUR", "0") or 0)
_ask_log: dict[str, list[float]] = {}


def _ask_allowed(request: Request) -> bool:
    if ASK_LIMIT_PER_HOUR <= 0:
        return True
    import time
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[0].strip()
    now = time.time()
    recent = [t for t in _ask_log.get(ip, []) if now - t < 3600]
    if len(recent) >= ASK_LIMIT_PER_HOUR:
        _ask_log[ip] = recent
        return False
    _ask_log[ip] = recent + [now]
    return True


ASK_LIMIT_MESSAGE = "You've reached this hour's limit for Ask Space questions. Please try again a little later."


@app.post("/space-question")
def space_question(payload: SpaceQuestionRequest, request: Request):
    if not ASK_SPACE_ENABLED:
        raise HTTPException(status_code=503, detail=ASK_SPACE_OFF_MESSAGE)
    if not _ask_allowed(request):
        raise HTTPException(status_code=429, detail=ASK_LIMIT_MESSAGE)
    try:
        return local_research_service.answer(
            payload.question,
            search_web=payload.search_web,
            include_videos=payload.include_videos,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc
    except LocalResearchError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc




@app.post("/space-question-stream")
def space_question_stream(payload: SpaceQuestionRequest, request: Request):
    allowed = ASK_SPACE_ENABLED and _ask_allowed(request)

    def generate():
        if not allowed:
            message = ASK_SPACE_OFF_MESSAGE if not ASK_SPACE_ENABLED else ASK_LIMIT_MESSAGE
            yield json.dumps({"type": "error", "message": message}) + "\n"
            return
        try:
            for event in local_research_service.stream_answer(
                payload.question,
                search_web=payload.search_web,
                include_videos=payload.include_videos,
            ):
                yield json.dumps(
                    event,
                    ensure_ascii=False,
                ) + "\n"
        except ValueError as exc:
            yield json.dumps(
                {
                    "type": "error",
                    "message": str(exc),
                },
                ensure_ascii=False,
            ) + "\n"
        except LocalResearchError as exc:
            yield json.dumps(
                {
                    "type": "error",
                    "message": str(exc),
                },
                ensure_ascii=False,
            ) + "\n"
        except Exception as exc:
            yield json.dumps(
                {
                    "type": "error",
                    "message": (
                        "Unexpected research error: "
                        f"{type(exc).__name__}: {exc}"
                    ),
                },
                ensure_ascii=False,
            ) + "\n"

    return StreamingResponse(
        generate(),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/space-question-provider-status")
def space_question_provider_status():
    if not ASK_SPACE_ENABLED:
        return {"disabled": True, "message": ASK_SPACE_OFF_MESSAGE, "ollama_ready": False, "model_ready": False}
    return local_research_service.status()


@app.get("/advanced-space-academy")
def advanced_space_academy(request: Request):
    return templates.TemplateResponse(request=request,name="advanced-space-academy.html",context={"modules":advanced_learning_service.modules(),"tracks":advanced_learning_service.tracks(),"levels":advanced_learning_service.levels(),"statistics":advanced_learning_service.statistics()})

@app.get("/advanced-learning-modules")
def advanced_learning_modules(track: str | None = Query(default=None), level: str | None = Query(default=None), q: str | None = Query(default=None)):
    records=advanced_learning_service.modules(track=track,level=level,query=q)
    return {"count":len(records),"statistics":advanced_learning_service.statistics(),"modules":records}

@app.get("/advanced-learning-modules/{module_id}")
def advanced_learning_module(module_id: str):
    record=advanced_learning_service.module(module_id)
    if not record: raise HTTPException(status_code=404,detail="Advanced learning module not found.")
    return record

@app.get("/learning-hub")
def learning_hub(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="learning-hub.html",
        context={
            "topics": learning_service.topics(),
            "categories": learning_service.categories(),
            "statistics": learning_service.statistics(),
        },
    )


@app.get("/learning-topics")
def learning_topics_api(
    category: str | None = Query(default=None),
    audience: str | None = Query(default=None),
    q: str | None = Query(default=None),
):
    records = learning_service.topics(
        category=category,
        audience=audience,
        query=q,
    )
    return {
        "count": len(records),
        "statistics": learning_service.statistics(),
        "topics": records,
    }


@app.get("/learning-topics/{topic_id}")
def learning_topic_api(topic_id: str):
    topic = learning_service.topic(topic_id)
    if not topic:
        raise HTTPException(
            status_code=404,
            detail="Learning topic not found.",
        )
    return topic


@app.get("/missions-view")
def missions_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="missions.html",
        context={
            "missions": knowledge_service.missions(sort="oldest"),
            "agencies": knowledge_service.agencies(),
            "facets": knowledge_service.mission_facets(),
            "statistics": knowledge_service.mission_statistics(),
            "metadata": knowledge_service.metadata(),
        },
    )


@app.get("/missions-view/{mission_id}")
def mission_detail_view(request: Request, mission_id: str):
    mission = knowledge_service.mission(mission_id)
    if not mission:
        raise HTTPException(status_code=404, detail="Space mission not found.")
    return templates.TemplateResponse(
        request=request,
        name="mission-detail.html",
        context={
            "mission": mission,
            "launch_vehicle": (
                launch_systems_service.resolve_vehicle_from_name(
                    mission.get("launch_vehicle")
                )
            ),
            "payload": launch_systems_service.payload_for_mission(
                mission_id
            ),
        },
    )





@app.get("/knowledge-graph-view")
def knowledge_graph_view(request: Request):
    return templates.TemplateResponse(request=request,name="knowledge-graph.html",context={"statistics":knowledge_graph_service.statistics(),"countries":knowledge_graph_service.countries(),"filters":organization_service.filter_options()})

@app.get("/country-ecosystems-view")
def country_ecosystems_view(request: Request):
    return templates.TemplateResponse(request=request,name="country-ecosystems.html",context={"countries":knowledge_graph_service.countries(),"statistics":knowledge_graph_service.statistics()})

@app.get("/knowledge-graph")
def knowledge_graph_api(country: str|None=Query(default=None),relationship: str|None=Query(default=None),limit:int=Query(default=250,ge=1,le=1000)):
    return knowledge_graph_service.graph(country=country,relationship=relationship,limit=limit)

@app.get("/country-ecosystems")
def country_ecosystems_api():
    return {"count":len(knowledge_graph_service.countries()),"countries":knowledge_graph_service.countries()}

@app.get("/organizations-view")
def organizations_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="organizations.html",
        context={
            "organizations": organization_service.organizations(),
            "statistics": organization_service.statistics(),
            "filters": organization_service.filter_options(),
        },
    )


@app.get("/organizations-view/{organization_id}")
def organization_detail_view(
    request: Request,
    organization_id: str,
):
    organization = organization_service.organization(organization_id)
    if not organization:
        raise HTTPException(
            status_code=404,
            detail="Organization not found.",
        )

    return templates.TemplateResponse(
        request=request,
        name="organization-detail.html",
        context={
            "organization": organization,
            "launch_vehicles": launch_systems_service.launch_vehicles(
                agency_id=organization_id
            ),
            "engines": launch_systems_service.engines(
                agency_id=organization_id
            ),
            "spacecraft": spacecraft_service.spacecraft(
                operator_id=organization_id
            ),
            "missions": knowledge_service.missions(
                agency_id=organization_id
            ),
        },
    )


@app.get("/organizations")
def organizations_api(
    organization_type: str | None = Query(default=None),
    role: str | None = Query(default=None),
    sector: str | None = Query(default=None),
    region: str | None = Query(default=None),
    country: str | None = Query(default=None),
    space_relevance: str | None = Query(default=None),
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
):
    records = organization_service.organizations(
        organization_type=organization_type,
        role=role,
        sector=sector,
        region=region,
        country=country,
        space_relevance=space_relevance,
        status=status,
        query=q,
    )
    return {
        "count": len(records),
        "statistics": organization_service.statistics(),
        "organizations": records,
    }


@app.get("/organizations/{organization_id}")
def organization_api(organization_id: str):
    record = organization_service.organization(organization_id)
    if not record:
        raise HTTPException(
            status_code=404,
            detail="Organization not found.",
        )
    return record


@app.get("/spacecraft-view")
def spacecraft_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="spacecraft.html",
        context={
            "spacecraft": spacecraft_service.spacecraft(),
            "statistics": spacecraft_service.statistics(),
        },
    )


@app.get("/spacecraft")
def spacecraft_api(operator_id: str | None = Query(default=None)):
    records = spacecraft_service.spacecraft(operator_id)
    return {"count": len(records), "spacecraft": records}


@app.get("/launch-vehicles-view")
def launch_vehicles_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="launch-vehicles.html",
        context={
            "launch_vehicles": launch_systems_service.launch_vehicles(),
            "statistics": launch_systems_service.statistics(),
            "agencies": knowledge_service.agencies(),
        },
    )


@app.get("/launch-vehicles-view/{vehicle_id}")
def launch_vehicle_detail_view(request: Request, vehicle_id: str):
    vehicle = launch_systems_service.launch_vehicle(vehicle_id)
    if not vehicle:
        raise HTTPException(
            status_code=404,
            detail="Launch vehicle not found.",
        )
    agencies = {
        item["id"]: item
        for item in knowledge_service.agencies()
    }
    vehicle["agencies"] = [
        agencies[agency_id]
        for agency_id in vehicle.get("agency_ids", [])
        if agency_id in agencies
    ]
    return templates.TemplateResponse(
        request=request,
        name="launch-vehicle-detail.html",
        context={"vehicle": vehicle},
    )


@app.get("/engines-view")
def engines_view(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="engines.html",
        context={
            "engines": launch_systems_service.engines(),
            "statistics": launch_systems_service.statistics(),
            "agencies": knowledge_service.agencies(),
        },
    )


@app.get("/engines-view/{engine_id}")
def engine_detail_view(request: Request, engine_id: str):
    engine = launch_systems_service.engine(engine_id)
    if not engine:
        raise HTTPException(
            status_code=404,
            detail="Rocket engine not found.",
        )
    vehicles = [
        vehicle
        for vehicle in launch_systems_service.launch_vehicles()
        if vehicle["id"] in engine.get("used_on", [])
    ]
    return templates.TemplateResponse(
        request=request,
        name="engine-detail.html",
        context={"engine": engine, "vehicles": vehicles},
    )



@app.get("/launch-vehicles")
def launch_vehicles_api(
    agency_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
):
    results = launch_systems_service.launch_vehicles(
        agency_id=agency_id,
        status=status,
        query=q,
    )
    return {
        "count": len(results),
        "statistics": launch_systems_service.statistics(),
        "launch_vehicles": results,
    }


@app.get("/launch-vehicles/{vehicle_id}")
def launch_vehicle_api(vehicle_id: str):
    result = launch_systems_service.launch_vehicle(vehicle_id)
    if not result:
        raise HTTPException(
            status_code=404,
            detail="Launch vehicle not found.",
        )
    return result


@app.get("/rocket-engines")
def rocket_engines_api(
    agency_id: str | None = Query(default=None),
    q: str | None = Query(default=None),
):
    results = launch_systems_service.engines(
        agency_id=agency_id,
        query=q,
    )
    return {
        "count": len(results),
        "engines": results,
    }


@app.get("/rocket-engines/{engine_id}")
def rocket_engine_api(engine_id: str):
    result = launch_systems_service.engine(engine_id)
    if not result:
        raise HTTPException(
            status_code=404,
            detail="Rocket engine not found.",
        )
    return result


@app.get("/mission-payloads")
def mission_payloads_api(
    mission_id: str | None = Query(default=None),
):
    results = launch_systems_service.payloads(mission_id)
    return {
        "count": len(results),
        "payloads": results,
    }


@app.get("/knowledge")
def knowledge_metadata():
    return knowledge_service.metadata()


@app.get("/agencies")
def agencies():
    return {"count": len(knowledge_service.agencies()), "agencies": knowledge_service.agencies()}


@app.get("/agencies/{agency_id}")
def agency(agency_id: str):
    result = knowledge_service.agency(agency_id)
    if not result:
        raise HTTPException(status_code=404, detail="Space agency not found.")
    return result


@app.get("/missions")
def missions(
    agency_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    target: str | None = Query(default=None),
    q: str | None = Query(default=None),
    decade: int | None = Query(default=None),
    category: str | None = Query(default=None),
    sort: str = Query(default="newest"),
):
    results = knowledge_service.missions(agency_id, status, target, q, decade, category, sort)
    return {"count": len(results), "missions": results, "facets": knowledge_service.mission_facets()}


@app.get("/missions/{mission_id}")
def mission(mission_id: str):
    result = knowledge_service.mission(mission_id)
    if not result:
        raise HTTPException(status_code=404, detail="Space mission not found.")
    return result


@app.get("/knowledge/sources")
def knowledge_sources():
    return {"count": len(knowledge_service.sources()), "sources": knowledge_service.sources()}


@app.get("/knowledge/source-registry")
def knowledge_source_registry():
    records = knowledge_service.source_registry()
    return {"count": len(records), "sources": records}


@app.get("/knowledge/sync-status")
def knowledge_sync_status():
    return knowledge_service.sync_status()


@app.get("/knowledge/quality")
def knowledge_quality():
    return knowledge_service.quality_summary()


@app.get("/knowledge/official-links")
def knowledge_official_links():
    missions = knowledge_service.missions()
    return {
        "count": len(missions),
        "mission_specific": sum(
            mission["official_link"]["kind"] == "mission"
            for mission in missions
        ),
        "agency_fallback": sum(
            mission["official_link"]["kind"] == "agency"
            for mission in missions
        ),
        "unavailable": sum(
            mission["official_link"]["kind"] == "unavailable"
            for mission in missions
        ),
        "links": [
            {
                "mission_id": mission["id"],
                "mission_name": mission["name"],
                **mission["official_link"],
            }
            for mission in missions
        ],
    }




@app.get("/research-diagnostics")
def research_diagnostics() -> dict:
    """Checks, from this server, how Ask Space's free sources respond. No keys are shown."""
    import socket
    import time
    from concurrent.futures import ThreadPoolExecutor, wait
    from urllib.request import Request as _Request, urlopen as _urlopen

    hosts = ["en.wikipedia.org", "html.duckduckgo.com", "lite.duckduckgo.com", "api.duckduckgo.com"]

    def tcp(host: str, family: int) -> str:
        started = time.monotonic()
        try:
            info = socket.getaddrinfo(host, 443, family, socket.SOCK_STREAM)
        except Exception as exc:  # noqa: BLE001
            return f"no address ({type(exc).__name__})"
        try:
            with socket.socket(family, socket.SOCK_STREAM) as sock:
                sock.settimeout(5)
                sock.connect(info[0][4])
            return f"ok in {time.monotonic() - started:.2f}s"
        except Exception as exc:  # noqa: BLE001
            return f"failed after {time.monotonic() - started:.2f}s ({type(exc).__name__})"

    def https(host: str) -> str:
        started = time.monotonic()
        try:
            request = _Request(f"https://{host}/", headers={"User-Agent": "SohogiSpace/11.5 diagnostics"})
            with _urlopen(request, timeout=8) as response:
                return f"HTTP {response.status} in {time.monotonic() - started:.2f}s"
        except Exception as exc:  # noqa: BLE001
            code = getattr(exc, "code", None)
            label = f"HTTP {code}" if code else type(exc).__name__
            return f"{label} after {time.monotonic() - started:.2f}s"

    tasks = {}
    pool = ThreadPoolExecutor(max_workers=13)
    tasks[("ask_space", "wikipedia_results")] = pool.submit(
        lambda: f"{len(local_research_service._wikipedia_search('What is a black hole?'))} extract(s)"
    )
    for host in hosts:
        tasks[(host, "ipv4")] = pool.submit(tcp, host, socket.AF_INET)
        tasks[(host, "ipv6")] = pool.submit(tcp, host, socket.AF_INET6)
        tasks[(host, "https")] = pool.submit(https, host)
    wait(tasks.values(), timeout=15)
    pool.shutdown(wait=False, cancel_futures=True)

    checks: dict = {host: {} for host in hosts + ["ask_space"]}
    for (host, kind), future in tasks.items():
        checks[host][kind] = future.result() if future.done() else "still waiting after 15s"
    return {
        "commit": os.getenv("RENDER_GIT_COMMIT", "local")[:7],
        "answer_engine": "gemini" if local_research_service.settings.uses_gemini else "ollama",
        "checks": checks,
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "healthy",
        "application": APP_NAME,
        "version": APP_VERSION,
        "architecture": "modular-v8",
    }


@app.get("/solar-system/positions")
def solar_system_positions(
    datetime_value: str = Query(alias="datetime"),
):
    try:
        return astronomy_service.solar_system_positions(
            parse_datetime(datetime_value)
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/moon")
def moon_information(
    datetime_value: str = Query(alias="datetime"),
):
    try:
        return astronomy_service.moon_information(
            parse_datetime(datetime_value)
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/stars/search")
def search_stars(
    q: str = Query(default="", max_length=80),
    limit: int = Query(default=100, ge=1, le=500),
):
    return astronomy_service.search_stars(q, limit)


@app.get("/local-sky")
def local_sky(
    latitude: float = Query(ge=-90, le=90),
    longitude: float = Query(ge=-180, le=180),
    datetime_value: str = Query(alias="datetime"),
    minimum_altitude: float = Query(default=0, ge=-90, le=90),
):
    try:
        return astronomy_service.local_sky(
            latitude,
            longitude,
            parse_datetime(datetime_value),
            minimum_altitude,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/asteroids/close-approaches")
def asteroid_close_approaches(
    start_date: date = Query(default_factory=date.today),
    end_date: date | None = Query(default=None),
):
    actual_end = end_date or start_date

    try:
        return space_data_service.asteroid_close_approaches(
            start_date,
            actual_end,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"NASA asteroid data is unavailable: {exc}",
        ) from exc



@app.get("/tracked-objects")
def tracked_objects():
    return {
        "position_status": "mixed",
        "objects": [
            {
                "id": "iss",
                "name": "ISS (Zarya)",
                "category": "space_station",
                "status": "live-feed-ready",
                "parent": "Earth",
                "altitude_km": 420,
                "velocity_km_per_second": 7.66,
            },
            {
                "id": "hubble",
                "name": "Hubble Space Telescope",
                "category": "space_telescope",
                "status": "live-feed-ready",
                "parent": "Earth",
                "altitude_km": 535,
                "velocity_km_per_second": 7.59,
            },
            {
                "id": "tiangong",
                "name": "Tiangong Space Station",
                "category": "space_station",
                "status": "catalogue",
                "parent": "Earth",
                "altitude_km": 390,
                "velocity_km_per_second": 7.68,
            },
            {
                "id": "voyager-1",
                "name": "Voyager 1",
                "category": "deep_space_probe",
                "status": "educational-marker",
                "parent": "Sun",
            },
            {
                "id": "c2023-a3",
                "name": "Comet C/2023 A3",
                "category": "comet",
                "status": "educational-marker",
                "parent": "Sun",
            },
        ],
    }


@app.get("/dashboard-data")
def dashboard_data(
    datetime_value: str = Query(alias="datetime"),
    latitude: float = Query(default=12.9716, ge=-90, le=90),
    longitude: float = Query(default=77.5946, ge=-180, le=180),
):
    observation_time = parse_datetime(datetime_value)

    solar = astronomy_service.solar_system_positions(observation_time)
    moon = astronomy_service.moon_information(observation_time)
    local = astronomy_service.local_sky(
        latitude,
        longitude,
        observation_time,
        0,
    )

    return {
        "observation_time_utc": solar["observation_time_utc"],
        "observer": {
            "latitude": latitude,
            "longitude": longitude,
        },
        "solar_system": solar,
        "moon": moon,
        "local_sky": local,
        "tracked_objects": tracked_objects(),
    }


@app.post("/sky", response_model=SkyResponse)
def create_sky_chart(request: SkyRequest) -> SkyResponse:
    try:
        objects, utc_datetime, image_path = generate_sky_chart(
            latitude=request.latitude,
            longitude=request.longitude,
            observation_datetime=request.datetime,
            minimum_altitude=request.minimum_altitude,
            output_directory=OUTPUT_DIR,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return SkyResponse(
        observer_latitude=request.latitude,
        observer_longitude=request.longitude,
        observation_time_utc=utc_datetime,
        visible_objects=[
            VisibleObject(**item)
            for item in objects
        ],
        image_path=str(image_path),
    )


@app.get("/sky-image/{filename}")
def get_sky_image(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    image_path = OUTPUT_DIR / safe_name

    if not image_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Image not found.",
        )

    return FileResponse(
        image_path,
        media_type="image/png",
    )
