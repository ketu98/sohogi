import json

from fastapi.testclient import TestClient

from app import core
from app.main import app
from app.services.media import MediaService

client = TestClient(app)


# ---------------------------------------------------------------- rockets
def test_every_mission_rocket_resolves_except_undecided():
    unresolved = {
        m["launch_vehicle"] for m in core.knowledge.missions()
        if m.get("launch_vehicle") and not core.launch_systems.resolve_vehicle_from_name(m["launch_vehicle"])
    }
    assert unresolved <= {"TBD", "Multiple launches planned", "Long March", "Multiple launch vehicles"}


def test_resolver_does_not_confuse_similar_names():
    resolve = core.launch_systems.resolve_vehicle_from_name
    assert resolve("Long March 3B")["id"] == "long-march-3b"
    assert resolve("H3")["id"] == "h3"
    assert resolve("Ariane 5G+")["id"] == "ariane-5"
    assert resolve("Soyuz-FG/Fregat")["id"] == "soyuz"
    assert resolve("GSLV Mk III")["id"] == "lvm3"


def test_engines_point_at_real_rockets():
    vehicles = {v["id"] for v in core.launch_systems.launch_vehicles()}
    for engine in core.launch_systems.engines():
        assert set(engine.get("used_on", [])) <= vehicles, engine["id"]


# ---------------------------------------------------------------- contributions
def test_contributions_are_sourced_and_link_to_real_records():
    records = json.loads((core.DATA_DIR / "mission_contributions.json").read_text(encoding="utf-8"))
    assert len(records) >= 40
    for record in records:
        assert core.knowledge.mission(record["mission_id"])
        assert record["source_url"].startswith("https://") and record["source_label"]
        assert record["contribution"]
        if record["organization_id"]:
            assert core.connections.entity(record["organization_id"])["url"], record["organization_id"]
        for item in record["items"]:
            assert core.connections.item(item["type"], item["id"]), item


def test_mission_team_links_rocket_engines_and_suppliers():
    team = core.connections.mission_team(core.knowledge.mission("apollo-11"))
    assert team["vehicle"]["id"] == "saturn-v"
    assert {e["id"] for e in team["engines"]} >= {"f-1", "j-2"}
    assert any(c["organization"]["url"] == "/organizations-view/northrop-grumman" for c in team["contributions"])


def test_organization_sees_missions_through_its_rockets_and_parts():
    involved = {e["mission"]["id"]: e["reasons"] for e in core.connections.missions_for_organization("aerojet-rocketdyne")}
    assert "apollo-11" in involved and "artemis-1" in involved
    assert core.connections.contributions_for_organization("hal")[0]["mission"]["id"] == "chandrayaan-3"


def test_pages_show_the_links():
    page = client.get("/missions-view/chandrayaan-3").text
    assert "Who made it happen" in page and "/organizations-view/hal" in page and "/media/mission/chandrayaan-3" in page
    assert "/missions-view/apollo-11" in client.get("/launch-vehicles-view/saturn-v").text
    assert "/missions-view/apollo-11" in client.get("/engines-view/f-1").text
    assert "/missions-view/jwst" in client.get("/organizations-view/northrop-grumman").text
    assert "/media/rocket/" in client.get("/launch-vehicles-view").text


# ---------------------------------------------------------------- pictures
def _page(title, thumb="https://upload.wikimedia.org/x/800px-a.jpg", **extra):
    return {"title": title, "thumbnail": {"source": thumb, "width": 800, "height": 600}, "pageimage": "A.jpg", **extra}


def test_media_lookup_by_title_and_redirect(tmp_path):
    calls = []

    def fake(url):
        calls.append(url)
        return {"query": {"redirects": [{"from": "Saturn V", "to": "Saturn V"}], "pages": [_page("Saturn V")]}}

    media = MediaService(tmp_path / "media.json", fetch_json=fake)
    media.register("rocket", "saturn-v", "Saturn V")
    record = media.lookup("rocket", "saturn-v")
    assert record["image"].startswith("https://upload.wikimedia.org/")
    assert record["credit_url"] == "https://commons.wikimedia.org/wiki/File:A.jpg"
    media.lookup("rocket", "saturn-v")
    assert len(calls) == 1  # cached


def test_media_search_rejects_unrelated_results(tmp_path):
    def fake(url):
        if "generator=search" in url:
            return {"query": {"pages": [_page("Banana", index=1)]}}
        return {"query": {"pages": [{"title": "Zorblax probe", "missing": True}]}}

    media = MediaService(tmp_path / "media.json", fetch_json=fake)
    media.register("mission", "zorblax", "Zorblax probe")
    assert media.lookup("mission", "zorblax") is None


def test_media_skips_disambiguation_pages(tmp_path):
    def fake(url):
        if "generator=search" in url:
            return {"query": {"pages": []}}
        return {"query": {"pages": [_page("Proton", pageprops={"disambiguation": ""})]}}

    media = MediaService(tmp_path / "media.json", fetch_json=fake)
    media.register("rocket", "proton", "Proton")
    assert media.lookup("rocket", "proton") is None


def test_media_network_failure_is_not_cached(tmp_path):
    def broken(url):
        raise OSError("offline")

    media = MediaService(tmp_path / "media.json", fetch_json=broken)
    media.register("engine", "f-1", "F-1")
    assert media.lookup("engine", "f-1") is None
    assert "engine/f-1" not in media._cache


def test_media_route_unknown_subject_404():
    assert client.get("/media/rocket/not-a-rocket", follow_redirects=False).status_code == 404
    assert client.get("/media/planet/earth", follow_redirects=False).status_code == 404


def test_every_page_has_phone_tabs_and_credit():
    for path in ("/", "/missions-view", "/learning-hub", "/engines-view/f-1"):
        page = client.get(path).text
        assert 'class="tabbar"' in page
        assert "Aniket Ghosh" in page and "All rights reserved" in page
    assert 'class="on" aria-current="page"' in client.get("/missions-view/apollo-11").text
