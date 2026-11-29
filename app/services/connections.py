"""Links between missions, rockets, engines, organizations and agencies.

This is what lets every page answer "who was involved?": which rocket and engines a
mission flew on, who built them, which organizations supplied which parts, and the
same questions in reverse from an organization's, rocket's or engine's own page.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class ConnectionsService:
    def __init__(self, data_dir: Path, knowledge, launch_systems, organizations) -> None:
        self.knowledge = knowledge
        self.launch_systems = launch_systems
        self.organizations = organizations
        path = data_dir / "mission_contributions.json"
        self._contributions: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        self._vehicle_missions: dict[str, list[dict[str, Any]]] | None = None

    # ------------------------------------------------------------ entity links
    def entity(self, ref: str | None, fallback_name: str | None = None) -> dict[str, Any]:
        """Resolve an id (or plain name) to {name, url, kind}. Organizations win over agencies."""
        if ref:
            org = self.organizations.organization(ref)
            if org:
                return {"id": ref, "name": org.get("short_name") or org["name"], "full_name": org["name"],
                        "url": f"/organizations-view/{ref}", "kind": "organization"}
            agency = self.knowledge.agency(ref)
            if agency:
                return {"id": ref, "name": agency.get("short_name") or agency["name"], "full_name": agency["name"],
                        "url": f"/agencies-view/{ref}", "kind": "agency"}
        name = fallback_name or ref or "Unknown"
        return {"id": None, "name": name, "full_name": name, "url": None, "kind": "name"}

    def item(self, kind: str, item_id: str) -> dict[str, Any] | None:
        if kind == "launch_vehicle":
            record = self.launch_systems.launch_vehicle(item_id)
            return record and {"kind": kind, "id": item_id, "name": record.get("short_name") or record["name"], "url": f"/launch-vehicles-view/{item_id}"}
        if kind == "engine":
            record = self.launch_systems.engine(item_id)
            return record and {"kind": kind, "id": item_id, "name": record["name"], "url": f"/engines-view/{item_id}"}
        return None

    def builders(self, record: dict[str, Any]) -> list[dict[str, Any]]:
        return [self.entity(ref, ref) for ref in record.get("builders", [])]

    # ------------------------------------------------------------ rockets and missions
    def _missions_by_vehicle(self) -> dict[str, list[dict[str, Any]]]:
        if self._vehicle_missions is None:
            index: dict[str, list[dict[str, Any]]] = {}
            for mission in self.knowledge.missions(sort="oldest"):
                vehicle = self.launch_systems.resolve_vehicle_from_name(mission.get("launch_vehicle"))
                if vehicle:
                    index.setdefault(vehicle["id"], []).append(mission)
            self._vehicle_missions = index
        return self._vehicle_missions

    def missions_for_vehicle(self, vehicle_id: str) -> list[dict[str, Any]]:
        return list(self._missions_by_vehicle().get(vehicle_id, []))

    def missions_for_engine(self, engine_id: str) -> list[dict[str, Any]]:
        engine = self.launch_systems.engine(engine_id) or {}
        seen: dict[str, dict[str, Any]] = {}
        for vehicle_id in engine.get("used_on", []):
            for mission in self.missions_for_vehicle(vehicle_id):
                seen.setdefault(mission["id"], mission)
        return sorted(seen.values(), key=lambda m: m.get("launch_date") or "")

    def engines_for_vehicle(self, vehicle: dict[str, Any]) -> list[dict[str, Any]]:
        ids: list[str] = []
        for stage in vehicle.get("stages_detail", []):
            for engine_id in stage.get("engine_ids", []):
                if engine_id not in ids:
                    ids.append(engine_id)
        for engine in self.launch_systems.engines():
            if vehicle["id"] in engine.get("used_on", []) and engine["id"] not in ids:
                ids.append(engine["id"])
        return [e for e in (self.launch_systems.engine(i) for i in ids) if e]

    # ------------------------------------------------------------ contributions
    def _decorate(self, record: dict[str, Any]) -> dict[str, Any]:
        out = dict(record)
        out["organization"] = self.entity(record.get("organization_id"), record.get("organization_name"))
        out["organization"]["display"] = record.get("organization_name") or out["organization"]["name"]
        out["linked_items"] = [i for i in (self.item(x["type"], x["id"]) for x in record.get("items", [])) if i]
        return out

    def contributions_for_mission(self, mission_id: str) -> list[dict[str, Any]]:
        return [self._decorate(r) for r in self._contributions if r["mission_id"] == mission_id]

    def contributions_for_organization(self, organization_id: str) -> list[dict[str, Any]]:
        out = []
        for record in self._contributions:
            if record.get("organization_id") == organization_id:
                item = self._decorate(record)
                item["mission"] = self.knowledge.mission(record["mission_id"])
                out.append(item)
        return out

    def missions_with_contributions(self) -> list[str]:
        return sorted({r["mission_id"] for r in self._contributions})

    def mission_team(self, mission: dict[str, Any]) -> dict[str, Any]:
        """Everything about who was involved in a mission, for its detail page."""
        vehicle = self.launch_systems.resolve_vehicle_from_name(mission.get("launch_vehicle"))
        return {
            "agencies": [self.entity(a) for a in mission.get("agency_ids", [])],
            "vehicle": vehicle,
            "vehicle_builders": self.builders(vehicle) if vehicle else [],
            "engines": [dict(e, builders_resolved=self.builders(e)) for e in self.engines_for_vehicle(vehicle)] if vehicle else [],
            "contributions": self.contributions_for_mission(mission["id"]),
        }

    # ------------------------------------------------------------ organization pages
    def built_by(self, organization_id: str) -> dict[str, list[dict[str, Any]]]:
        vehicles = [v for v in self.launch_systems.launch_vehicles() if organization_id in v.get("builders", []) or organization_id in v.get("agency_ids", [])]
        engines = [e for e in self.launch_systems.engines() if organization_id in e.get("builders", []) or organization_id in e.get("agency_ids", [])]
        return {"launch_vehicles": vehicles, "engines": engines}

    def missions_for_organization(self, organization_id: str) -> list[dict[str, Any]]:
        """Missions an organization led, supplied, or built the rocket for."""
        found: dict[str, dict[str, Any]] = {}

        def note(mission, reason):
            if not mission:
                return
            entry = found.setdefault(mission["id"], {"mission": mission, "reasons": []})
            if reason not in entry["reasons"]:
                entry["reasons"].append(reason)

        for mission in self.knowledge.missions(agency_id=organization_id):
            note(mission, "Lead agency")
        for record in self._contributions:
            if record.get("organization_id") == organization_id:
                note(self.knowledge.mission(record["mission_id"]), record.get("role") or "Contributor")
        built = self.built_by(organization_id)
        for vehicle in built["launch_vehicles"]:
            if organization_id in vehicle.get("builders", []):
                for mission in self.missions_for_vehicle(vehicle["id"]):
                    note(mission, f"Built the {vehicle.get('short_name') or vehicle['name']}")
        for engine in built["engines"]:
            if organization_id in engine.get("builders", []):
                for mission in self.missions_for_engine(engine["id"]):
                    note(mission, f"{engine['name']} engines")
        return sorted(found.values(), key=lambda e: e["mission"].get("launch_date") or "")
