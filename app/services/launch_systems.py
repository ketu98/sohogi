from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


class LaunchSystemsService:
    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root
        self._vehicles = self._load_directory("launch_vehicles")
        self._engines = self._load_directory("engines")
        self._payloads = self._load_directory("payloads")

    def _load_directory(self, name: str) -> list[dict[str, Any]]:
        directory = self.data_root / name
        if not directory.exists():
            return []
        return [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(directory.glob("*.json"))
        ]

    def reload(self) -> None:
        self._vehicles = self._load_directory("launch_vehicles")
        self._engines = self._load_directory("engines")
        self._payloads = self._load_directory("payloads")

    def launch_vehicles(
        self,
        agency_id: str | None = None,
        status: str | None = None,
        query: str | None = None,
    ) -> list[dict[str, Any]]:
        normalized_query = (query or "").strip().lower()
        engines = {item["id"]: item for item in self._engines}
        results = []

        for vehicle in self._vehicles:
            if agency_id and agency_id not in vehicle.get("agency_ids", []):
                continue
            if status and vehicle.get("status") != status:
                continue

            if normalized_query:
                haystack = " ".join(
                    [
                        vehicle.get("name", ""),
                        vehicle.get("short_name", ""),
                        vehicle.get("country", ""),
                        vehicle.get("summary", ""),
                        " ".join(vehicle.get("configurations", [])),
                    ]
                ).lower()
                if normalized_query not in haystack:
                    continue

            item = dict(vehicle)
            item["engines"] = []
            engine_ids: list[str] = []

            for stage in item.get("stages_detail", []):
                for engine_id in stage.get("engine_ids", []):
                    if engine_id not in engine_ids:
                        engine_ids.append(engine_id)

            item["engines"] = [
                engines[engine_id]
                for engine_id in engine_ids
                if engine_id in engines
            ]
            results.append(item)

        return sorted(
            results,
            key=lambda item: (
                item.get("status") != "active",
                item.get("short_name", "").lower(),
            ),
        )

    def launch_vehicle(self, vehicle_id: str) -> dict[str, Any] | None:
        return next(
            (
                item
                for item in self.launch_vehicles()
                if item["id"] == vehicle_id
            ),
            None,
        )

    def engines(
        self,
        agency_id: str | None = None,
        query: str | None = None,
    ) -> list[dict[str, Any]]:
        normalized_query = (query or "").strip().lower()
        results = []

        for engine in self._engines:
            if agency_id and agency_id not in engine.get("agency_ids", []):
                continue
            if normalized_query:
                haystack = " ".join(
                    [
                        engine.get("name", ""),
                        engine.get("type", ""),
                        engine.get("propellant", ""),
                        engine.get("summary", ""),
                    ]
                ).lower()
                if normalized_query not in haystack:
                    continue
            results.append(dict(engine))

        return sorted(results, key=lambda item: item["name"].lower())

    def engine(self, engine_id: str) -> dict[str, Any] | None:
        return next(
            (item for item in self.engines() if item["id"] == engine_id),
            None,
        )

    def payloads(self, mission_id: str | None = None) -> list[dict[str, Any]]:
        records = [
            dict(item)
            for item in self._payloads
            if not mission_id or item.get("mission_id") == mission_id
        ]
        vehicles = {item["id"]: item for item in self._vehicles}

        for payload in records:
            launcher_id = payload.get("launcher_id")
            payload["launcher"] = (
                vehicles.get(launcher_id)
                if launcher_id
                else None
            )

        return records

    def payload_for_mission(self, mission_id: str) -> dict[str, Any] | None:
        return next(iter(self.payloads(mission_id)), None)

    # Names used in mission records -> launch vehicle ids. Keys are lower-case with
    # everything except letters and digits removed.
    VEHICLE_ALIASES = {
        "pslv": "pslv", "pslvxl": "pslv", "pslvdl": "pslv", "pslvql": "pslv", "polarsatellitelaunchvehicle": "pslv",
        "gslv": "gslv-mk-ii", "gslvmkii": "gslv-mk-ii", "geosynchronoussatellitelaunchvehicle": "gslv-mk-ii",
        "lvm3": "lvm3", "gslvmkiii": "lvm3", "gslvmarkiii": "lvm3", "humanratedlvm3": "lvm3", "hrlvm3": "lvm3",
        "sslv": "sslv", "slv3": "slv-3",
        "sls": "sls-block-1", "slsblock1": "sls-block-1", "spacelaunchsystem": "sls-block-1",
        "ariane6": "ariane-6", "ariane62": "ariane-6", "ariane64": "ariane-6",
        "ariane5": "ariane-5", "ariane5eca": "ariane-5", "ariane5g": "ariane-5", "ariane5gplus": "ariane-5", "ariane5es": "ariane-5",
        "ariane1": "ariane-1", "vegac": "vega-c",
        "h3": "h3", "hiia": "h-iia", "h2a": "h-iia", "mv": "m-v",
        "falcon9": "falcon-9", "falconheavy": "falcon-heavy", "starship": "starship",
        "saturnv": "saturn-v", "atlasv": "atlas-v", "deltaii": "delta-ii", "deltaivheavy": "delta-iv-heavy",
        "titaniiiecentaur": "titan-iiie", "titaniiie": "titan-iiie", "titanivbcentaur": "titan-ivb", "titanivb": "titan-ivb",
        "atlascentaur": "atlas-legacy", "atlasagena": "atlas-legacy", "atlasiias": "atlas-legacy",
        "longmarch5": "long-march-5", "longmarch5b": "long-march-5", "longmarch3b": "long-march-3b",
        "soyuzfgfregat": "soyuz", "soyuzstbfregat": "soyuz", "soyuzfg": "soyuz", "soyuz2": "soyuz", "soyuz": "soyuz",
        "protonmbrizm": "proton", "protonk": "proton", "protonm": "proton", "proton": "proton",
        "molniyam": "r-7", "vostokk": "r-7", "luna8k72": "r-7", "sputnik8k71ps": "r-7",
        "spaceshuttle": "space-shuttle", "spaceshuttleatlantisius": "space-shuttle", "spaceshuttlediscoveryius": "space-shuttle",
        "spaceshuttlecolumbiaius": "space-shuttle", "spaceshuttlediscovery": "space-shuttle",
    }

    def resolve_vehicle_from_name(
        self,
        launch_vehicle_name: str | None,
    ) -> dict[str, Any] | None:
        """Find the launch vehicle a mission flew on from the free-text name in its record."""
        raw = (launch_vehicle_name or "").strip().lower()
        if not raw:
            return None
        simplified = re.sub(r"[^a-z0-9]+", "", raw.replace("+", "plus"))
        target_id = self.VEHICLE_ALIASES.get(simplified)
        if target_id:
            return self.launch_vehicle(target_id)

        # Fall back to whole-word matching, so "Long March 3B" can never match "H3".
        words = set(re.findall(r"[a-z0-9]+", raw))
        for vehicle in self.launch_vehicles():
            for candidate in [vehicle.get("name", ""), vehicle.get("short_name", ""), *vehicle.get("configurations", [])]:
                tokens = re.findall(r"[a-z0-9]+", candidate.lower())
                if tokens and len("".join(tokens)) >= 3 and set(tokens) <= words:
                    return vehicle
        return None

    def missions_for_vehicle(self, vehicle_id: str, missions: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Missions (from the mission catalogue) that flew on this launch vehicle."""
        return [
            mission for mission in missions
            if (resolved := self.resolve_vehicle_from_name(mission.get("launch_vehicle"))) and resolved["id"] == vehicle_id
        ]

    def statistics(self) -> dict[str, int]:
        return {
            "launch_vehicle_count": len(self._vehicles),
            "active_launch_vehicle_count": sum(
                item.get("status") == "active"
                for item in self._vehicles
            ),
            "engine_count": len(self._engines),
            "payload_manifest_count": len(self._payloads),
            "agency_count_with_launchers": len(
                {
                    agency_id
                    for vehicle in self._vehicles
                    for agency_id in vehicle.get("agency_ids", [])
                }
            ),
        }
