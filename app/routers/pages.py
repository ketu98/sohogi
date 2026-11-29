"""HTML pages. Every page is rendered through core.render so it gets the shared layout."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app import core
from app.core import found, render

router = APIRouter(default_response_class=HTMLResponse, tags=["pages"])

FEATURED_VEHICLES = ["pslv", "gslv-mk-ii", "lvm3", "sslv", "falcon-9", "falcon-heavy", "starship"]
# Missions that rotate through the home page's "mission spotlight", one per day.
SPOTLIGHT_MISSIONS = [
    "chandrayaan-3", "apollo-11", "jwst", "perseverance", "mangalyaan",
    "voyager-1", "aditya-l1", "hubble", "artemis-1", "cassini-huygens", "new-horizons",
    "chandrayaan-1", "rosetta", "juno", "parker-solar-probe", "sputnik-1", "vostok-1", "chandrayaan-2",
]


def _daily(items: list, salt: int = 0):
    """Pick the same item all day, a different one tomorrow."""
    return items[(date.today().toordinal() + salt) % len(items)] if items else None


# ---------------------------------------------------------------- home and 3D views
@router.get("/")
def home(request: Request):
    launch = core.launch_systems
    return render(
        request,
        "command-center.html",
        launch_statistics=launch.statistics(),
        featured_launch_vehicles=[v for i in FEATURED_VEHICLES if (v := launch.launch_vehicle(i))],
        featured_engines=launch.engines(agency_id="isro")[:4] + launch.engines(agency_id="spacex")[:4],
        featured_spacecraft=core.spacecraft.spacecraft(operator_id="spacex"),
        featured_organizations=core.organizations.organizations(featured_only=True)[:12],
        organization_statistics=core.organizations.statistics(),
        mission_statistics=core.knowledge.mission_statistics(),
        learning_statistics=core.learning.statistics(),
        academy_statistics=core.advanced_learning.statistics(),
        lesson_of_the_day=_daily(core.learning.topics()),
        spotlight_mission=_daily([m for i in SPOTLIGHT_MISSIONS if (m := core.knowledge.mission(i))], salt=3),
    )


@router.get("/solar-system-view")
def solar_system_view(request: Request):
    return render(request, "solar-system.html")


@router.get("/earth-view")
def earth_view(request: Request):
    return render(request, "earth.html")


@router.get("/moon-view")
def moon_view(request: Request):
    return render(request, "moon.html")


@router.get("/stars-view")
def stars_view(request: Request):
    return render(request, "stars.html")


@router.get("/local-sky-view")
def local_sky_view(request: Request):
    return render(request, "local-sky.html")


# ---------------------------------------------------------------- learning
@router.get("/learning-hub")
def learning_hub(request: Request):
    return render(
        request,
        "learning-hub.html",
        topics=core.learning.topics(),
        categories=core.learning.categories(),
        statistics=core.learning.statistics(),
    )


@router.get("/advanced-space-academy")
def advanced_space_academy(request: Request):
    academy = core.advanced_learning
    return render(
        request,
        "advanced-space-academy.html",
        modules=academy.modules(),
        tracks=academy.tracks(),
        levels=academy.levels(),
        statistics=academy.statistics(),
    )


@router.get("/space-question-desk")
def space_question_desk(request: Request):
    return render(request, "space-question-desk.html")


# ---------------------------------------------------------------- database
@router.get("/missions-view")
def missions_view(request: Request):
    knowledge = core.knowledge
    return render(
        request,
        "missions.html",
        missions=knowledge.missions(sort="oldest"),
        agencies=knowledge.agencies(),
        facets=knowledge.mission_facets(),
        statistics=knowledge.mission_statistics(),
        metadata=knowledge.metadata(),
    )


@router.get("/missions-view/{mission_id}")
def mission_detail_view(request: Request, mission_id: str):
    mission = found(core.knowledge.mission(mission_id), "Space mission")
    return render(
        request,
        "mission-detail.html",
        mission=mission,
        launch_vehicle=core.launch_systems.resolve_vehicle_from_name(mission.get("launch_vehicle")),
        payload=core.launch_systems.payload_for_mission(mission_id),
        team=core.connections.mission_team(mission),
    )


@router.get("/agencies-view")
def agencies_view(request: Request):
    knowledge = core.knowledge
    return render(
        request,
        "agencies.html",
        agencies=knowledge.agencies(),
        facets=knowledge.mission_facets(),
        metadata=knowledge.metadata(),
    )


@router.get("/agencies-view/{agency_id}")
def agency_detail_view(request: Request, agency_id: str):
    agency = found(core.knowledge.agency(agency_id), "Space agency")
    return render(
        request,
        "agency-detail.html",
        agency=agency,
        launch_vehicles=core.launch_systems.launch_vehicles(agency_id=agency_id),
        engines=core.launch_systems.engines(agency_id=agency_id),
        missions=core.knowledge.missions(agency_id=agency_id),
        involvement=core.connections.missions_for_organization(agency_id),
        contributions=core.connections.contributions_for_organization(agency_id),
        built=core.connections.built_by(agency_id),
    )


@router.get("/organizations-view")
def organizations_view(request: Request):
    orgs = core.organizations
    return render(
        request,
        "organizations.html",
        organizations=orgs.organizations(),
        statistics=orgs.statistics(),
        filters=orgs.filter_options(),
    )


@router.get("/organizations-view/{organization_id}")
def organization_detail_view(request: Request, organization_id: str):
    organization = found(core.organizations.organization(organization_id), "Organization")
    return render(
        request,
        "organization-detail.html",
        organization=organization,
        launch_vehicles=core.launch_systems.launch_vehicles(agency_id=organization_id),
        engines=core.launch_systems.engines(agency_id=organization_id),
        spacecraft=core.spacecraft.spacecraft(operator_id=organization_id),
        missions=core.knowledge.missions(agency_id=organization_id),
        involvement=core.connections.missions_for_organization(organization_id),
        contributions=core.connections.contributions_for_organization(organization_id),
        built=core.connections.built_by(organization_id),
    )


@router.get("/launch-vehicles-view")
def launch_vehicles_view(request: Request):
    return render(
        request,
        "launch-vehicles.html",
        launch_vehicles=core.launch_systems.launch_vehicles(),
        statistics=core.launch_systems.statistics(),
        agencies=core.knowledge.agencies(),
    )


@router.get("/launch-vehicles-view/{vehicle_id}")
def launch_vehicle_detail_view(request: Request, vehicle_id: str):
    vehicle = dict(found(core.launch_systems.launch_vehicle(vehicle_id), "Launch vehicle"))
    agencies = {item["id"]: item for item in core.knowledge.agencies()}
    vehicle["agencies"] = [agencies[a] for a in vehicle.get("agency_ids", []) if a in agencies]
    connections = core.connections
    return render(
        request,
        "launch-vehicle-detail.html",
        vehicle=vehicle,
        builders=connections.builders(vehicle),
        missions=connections.missions_for_vehicle(vehicle_id),
        engine_records=[dict(e, builders_resolved=connections.builders(e)) for e in connections.engines_for_vehicle(vehicle)],
    )


@router.get("/engines-view")
def engines_view(request: Request):
    return render(
        request,
        "engines.html",
        engines=core.launch_systems.engines(),
        statistics=core.launch_systems.statistics(),
        agencies=core.knowledge.agencies(),
    )


@router.get("/engines-view/{engine_id}")
def engine_detail_view(request: Request, engine_id: str):
    engine = found(core.launch_systems.engine(engine_id), "Rocket engine")
    vehicles = [v for v in core.launch_systems.launch_vehicles() if v["id"] in engine.get("used_on", [])]
    return render(
        request,
        "engine-detail.html",
        engine=engine,
        vehicles=vehicles,
        builders=core.connections.builders(engine),
        missions=core.connections.missions_for_engine(engine_id),
    )


@router.get("/spacecraft-view")
def spacecraft_view(request: Request):
    return render(
        request,
        "spacecraft.html",
        spacecraft=core.spacecraft.spacecraft(),
        statistics=core.spacecraft.statistics(),
    )


@router.get("/knowledge-graph-view")
def knowledge_graph_view(request: Request):
    return render(
        request,
        "knowledge-graph.html",
        statistics=core.knowledge_graph.statistics(),
        countries=core.knowledge_graph.countries(),
        filters=core.organizations.filter_options(),
    )


@router.get("/country-ecosystems-view")
def country_ecosystems_view(request: Request):
    return render(
        request,
        "country-ecosystems.html",
        countries=core.knowledge_graph.countries(),
        statistics=core.knowledge_graph.statistics(),
    )
