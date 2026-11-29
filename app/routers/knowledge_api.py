"""JSON API for the space database: missions, agencies, organizations, rockets, learning content."""
from __future__ import annotations

from fastapi import APIRouter, Query

from app import core
from app.core import found

router = APIRouter(tags=["knowledge"])


# ---------------------------------------------------------------- missions and agencies
@router.get("/missions")
def missions(
    agency_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    target: str | None = Query(default=None),
    q: str | None = Query(default=None),
    decade: int | None = Query(default=None),
    category: str | None = Query(default=None),
    sort: str = Query(default="newest"),
):
    results = core.knowledge.missions(agency_id, status, target, q, decade, category, sort)
    return {"count": len(results), "missions": results, "facets": core.knowledge.mission_facets()}


@router.get("/missions/{mission_id}")
def mission(mission_id: str):
    return found(core.knowledge.mission(mission_id), "Space mission")


@router.get("/agencies")
def agencies():
    records = core.knowledge.agencies()
    return {"count": len(records), "agencies": records}


@router.get("/agencies/{agency_id}")
def agency(agency_id: str):
    return found(core.knowledge.agency(agency_id), "Space agency")


# ---------------------------------------------------------------- organizations and graph
@router.get("/organizations")
def organizations(
    organization_type: str | None = Query(default=None),
    role: str | None = Query(default=None),
    sector: str | None = Query(default=None),
    region: str | None = Query(default=None),
    country: str | None = Query(default=None),
    space_relevance: str | None = Query(default=None),
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
):
    records = core.organizations.organizations(
        organization_type=organization_type,
        role=role,
        sector=sector,
        region=region,
        country=country,
        space_relevance=space_relevance,
        status=status,
        query=q,
    )
    return {"count": len(records), "statistics": core.organizations.statistics(), "organizations": records}


@router.get("/organizations/{organization_id}")
def organization(organization_id: str):
    return found(core.organizations.organization(organization_id), "Organization")


@router.get("/knowledge-graph")
def knowledge_graph(
    country: str | None = Query(default=None),
    relationship: str | None = Query(default=None),
    limit: int = Query(default=250, ge=1, le=1000),
):
    return core.knowledge_graph.graph(country=country, relationship=relationship, limit=limit)


@router.get("/country-ecosystems")
def country_ecosystems():
    countries = core.knowledge_graph.countries()
    return {"count": len(countries), "countries": countries}


# ---------------------------------------------------------------- launch systems and spacecraft
@router.get("/launch-vehicles")
def launch_vehicles(
    agency_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
):
    results = core.launch_systems.launch_vehicles(agency_id=agency_id, status=status, query=q)
    return {"count": len(results), "statistics": core.launch_systems.statistics(), "launch_vehicles": results}


@router.get("/launch-vehicles/{vehicle_id}")
def launch_vehicle(vehicle_id: str):
    return found(core.launch_systems.launch_vehicle(vehicle_id), "Launch vehicle")


@router.get("/rocket-engines")
def rocket_engines(agency_id: str | None = Query(default=None), q: str | None = Query(default=None)):
    results = core.launch_systems.engines(agency_id=agency_id, query=q)
    return {"count": len(results), "engines": results}


@router.get("/rocket-engines/{engine_id}")
def rocket_engine(engine_id: str):
    return found(core.launch_systems.engine(engine_id), "Rocket engine")


@router.get("/mission-payloads")
def mission_payloads(mission_id: str | None = Query(default=None)):
    results = core.launch_systems.payloads(mission_id)
    return {"count": len(results), "payloads": results}


@router.get("/spacecraft")
def spacecraft(operator_id: str | None = Query(default=None)):
    records = core.spacecraft.spacecraft(operator_id)
    return {"count": len(records), "spacecraft": records}


# ---------------------------------------------------------------- learning content
@router.get("/learning-topics")
def learning_topics(
    category: str | None = Query(default=None),
    audience: str | None = Query(default=None),
    q: str | None = Query(default=None),
):
    records = core.learning.topics(category=category, audience=audience, query=q)
    return {"count": len(records), "statistics": core.learning.statistics(), "topics": records}


@router.get("/learning-topics/{topic_id}")
def learning_topic(topic_id: str):
    return found(core.learning.topic(topic_id), "Learning topic")


@router.get("/advanced-learning-modules")
def advanced_learning_modules(
    track: str | None = Query(default=None),
    level: str | None = Query(default=None),
    q: str | None = Query(default=None),
):
    records = core.advanced_learning.modules(track=track, level=level, query=q)
    return {"count": len(records), "statistics": core.advanced_learning.statistics(), "modules": records}


@router.get("/advanced-learning-modules/{module_id}")
def advanced_learning_module(module_id: str):
    return found(core.advanced_learning.module(module_id), "Advanced learning module")


# ---------------------------------------------------------------- catalogue provenance and quality
@router.get("/knowledge")
def knowledge_metadata():
    return core.knowledge.metadata()


@router.get("/knowledge/sources")
def knowledge_sources():
    sources = core.knowledge.sources()
    return {"count": len(sources), "sources": sources}


@router.get("/knowledge/source-registry")
def knowledge_source_registry():
    records = core.knowledge.source_registry()
    return {"count": len(records), "sources": records}


@router.get("/knowledge/sync-status")
def knowledge_sync_status():
    return core.knowledge.sync_status()


@router.get("/knowledge/quality")
def knowledge_quality():
    return core.knowledge.quality_summary()


@router.get("/knowledge/official-links")
def knowledge_official_links():
    missions = core.knowledge.missions()
    kinds = [m["official_link"]["kind"] for m in missions]
    return {
        "count": len(missions),
        "mission_specific": kinds.count("mission"),
        "agency_fallback": kinds.count("agency"),
        "unavailable": kinds.count("unavailable"),
        "links": [
            {"mission_id": m["id"], "mission_name": m["name"], **m["official_link"]}
            for m in missions
        ],
    }


# ---------------------------------------------------------------- verified facts used by Ask Space
@router.get("/verified-space-facts")
def verified_space_facts():
    facts = core.space_questions._facts
    return {"count": len(facts), "facts": facts}


@router.get("/space-knowledge-coverage")
def space_knowledge_coverage():
    facts = core.space_questions._facts
    entities: dict[str, int] = {}
    intents: dict[str, int] = {}
    publishers: dict[str, int] = {}
    for fact in facts:
        for entity in fact.get("entities", [fact.get("entity", "")]):
            if entity:
                entities[entity] = entities.get(entity, 0) + 1
        for intent in fact.get("intents", []):
            intents[intent] = intents.get(intent, 0) + 1
        for source in fact.get("sources", []):
            name = source.get("publisher", "Unknown")
            publishers[name] = publishers.get(name, 0) + 1

    def ranked(counts: dict[str, int]) -> dict[str, int]:
        return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))

    return {
        "verified_fact_count": len(facts),
        "entities": ranked(entities),
        "intents": ranked(intents),
        "source_publishers": publishers,
    }


@router.get("/space-knowledge-audit")
def space_knowledge_audit():
    facts = core.space_questions._facts
    required = {
        "sources": "missing_sources",
        "question_patterns": "missing_question_patterns",
        "entities": "missing_entities",
        "intents": "missing_intents",
    }
    issues = [
        {"id": fact.get("id"), "issue": issue}
        for fact in facts
        for field, issue in required.items()
        if not fact.get(field)
    ]
    return {"fact_count": len(facts), "issue_count": len(issues), "issues": issues}
