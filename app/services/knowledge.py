from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class SpaceKnowledgeService:
    """Directory-backed space knowledge service with filtering and statistics."""

    def __init__(self, data_path: Path) -> None:
        self.data_path = data_path
        self.data_root = data_path.parent
        self._payload = self._load()
        verified_path = self.data_root / "verified_mission_urls.json"
        self._verified_mission_urls = (
            self._load_json(verified_path)
            if verified_path.exists()
            else {}
        )

    def _load_json(self, path: Path) -> Any:
        with path.open("r", encoding="utf-8") as stream:
            return json.load(stream)

    def _load(self) -> dict[str, Any]:
        agency_dir = self.data_root / "agencies"
        mission_dir = self.data_root / "missions"
        if agency_dir.exists() and mission_dir.exists():
            agencies = [self._load_json(path) for path in sorted(agency_dir.glob("*.json"))]
            missions: list[dict[str, Any]] = []
            for path in sorted(mission_dir.glob("*.json")):
                payload = self._load_json(path)
                missions.extend(payload if isinstance(payload, list) else [payload])
            source_path = self.data_root / "sources.json"
            sources = self._load_json(source_path) if source_path.exists() else []
            return {"agencies": agencies, "missions": missions, "sources": sources}
        return self._load_json(self.data_path)

    def reload(self) -> None:
        self._payload = self._load()

    def metadata(self) -> dict[str, Any]:
        missions = self._payload["missions"]
        years = [int(item["launch_date"][:4]) for item in missions]
        return {
            "dataset": "Sohogi global mission and agency registry",
            "loaded_at_utc": datetime.now(timezone.utc).isoformat(),
            "agency_count": len(self._payload["agencies"]),
            "mission_count": len(missions),
            "source_count": len(self._payload["sources"]),
            "earliest_year": min(years) if years else None,
            "latest_year": max(years) if years else None,
            "update_architecture": "directory-backed-source-registry",
        }

    def agencies(self, query: str | None = None, country: str | None = None, type_: str | None = None) -> list[dict[str, Any]]:
        missions = self._payload["missions"]
        q = (query or "").strip().lower()
        country_norm = (country or "").strip().lower()
        type_norm = (type_ or "").strip().lower()
        results = []
        for agency in self._payload["agencies"]:
            if q and q not in " ".join([agency["name"], agency["short_name"], agency["country"], agency.get("summary","")]).lower(): continue
            if country_norm and country_norm not in agency["country"].lower(): continue
            if type_norm and type_norm not in agency["type"].lower(): continue
            item = dict(agency)
            item["mission_count"] = sum(agency["id"] in mission["agency_ids"] or agency["id"] in mission.get("partner_agency_ids",[]) for mission in missions)
            results.append(item)
        return sorted(results, key=lambda x: (not x.get("is_featured",False), x["short_name"].lower()))

    def agency(self, agency_id: str) -> dict[str, Any] | None:
        agency = next((item for item in self.agencies() if item["id"] == agency_id), None)
        if not agency: return None
        agency["missions"] = self.missions(agency_id=agency_id)
        return agency

    def _is_valid_http_url(self, value: Any) -> bool:
        if not isinstance(value, str):
            return False
        value = value.strip()
        return value.startswith("https://") or value.startswith("http://")

    def _resolve_mission_link(
        self,
        mission: dict[str, Any],
        agencies: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        override = self._verified_mission_urls.get(mission.get("id", ""))
        if override and self._is_valid_http_url(override.get("url")):
            return {
                "url": override["url"],
                "label": override.get(
                    "label",
                    "Open official mission page",
                ),
                "kind": "mission",
                "is_fallback": False,
                "verified_at_utc": override.get(
                    "verified_at_utc",
                    "",
                ),
            }

        for field in ("official_url", "source_url"):
            candidate = mission.get(field)
            if self._is_valid_http_url(candidate):
                return {
                    "url": candidate.strip(),
                    "label": "Open official mission source",
                    "kind": "mission",
                    "is_fallback": False,
                    "verified_at_utc": mission.get(
                        "last_verified_at_utc",
                        "",
                    ),
                }

        primary_ids = mission.get("agency_ids", [])
        for agency_id in primary_ids:
            agency = agencies.get(agency_id)
            if not agency:
                continue
            candidate = agency.get("official_url")
            if self._is_valid_http_url(candidate):
                return {
                    "url": candidate.strip(),
                    "label": (
                        f"Open {agency.get('short_name', 'agency')} "
                        "official website"
                    ),
                    "kind": "agency",
                    "is_fallback": True,
                    "verified_at_utc": "",
                }

        return {
            "url": "",
            "label": "Official source unavailable",
            "kind": "unavailable",
            "is_fallback": True,
            "verified_at_utc": "",
        }

    def missions(self, agency_id: str | None = None, status: str | None = None, target: str | None = None, query: str | None = None, decade: int | None = None, category: str | None = None, sort: str = "newest") -> list[dict[str, Any]]:
        agencies = {item["id"]: item for item in self._payload["agencies"]}
        q = (query or "").strip().lower(); target_n=(target or "").strip().lower(); category_n=(category or "").strip().lower()
        results=[]
        for mission in self._payload["missions"]:
            ids = list(dict.fromkeys(mission["agency_ids"] + mission.get("partner_agency_ids",[])))
            if agency_id and agency_id not in ids: continue
            if status and mission["status"] != status: continue
            if target_n and target_n not in mission["target"].lower(): continue
            if category_n and category_n not in mission["category"].lower(): continue
            if decade is not None and int(mission["launch_date"][:4])//10*10 != decade: continue
            if q:
                haystack=" ".join([mission["name"],mission["summary"],mission["target"],mission["category"],mission.get("launch_vehicle","")]+[agencies[i]["short_name"] for i in ids if i in agencies]).lower()
                if q not in haystack: continue
            item=dict(mission)
            item.setdefault("source_url", item.get("official_url", ""))
            item.setdefault("last_verified_at_utc", "")
            item.setdefault("data_confidence", "curated")
            item.setdefault("trust_level", "curated")
            item["agencies"]=[
                {
                    "id": agencies[i]["id"],
                    "short_name": agencies[i]["short_name"],
                    "name": agencies[i]["name"],
                }
                for i in ids
                if i in agencies
            ]
            item["launch_year"]=int(item["launch_date"][:4])
            item["official_link"] = self._resolve_mission_link(
                item,
                agencies,
            )
            results.append(item)
        reverse = sort != "oldest"
        return sorted(results,key=lambda x:x["launch_date"],reverse=reverse)

    def mission(self, mission_id: str) -> dict[str, Any] | None:
        return next((item for item in self.missions() if item["id"] == mission_id), None)

    def mission_facets(self) -> dict[str, Any]:
        missions=self._payload["missions"]
        return {
            "statuses": sorted({x["status"] for x in missions}),
            "targets": sorted({x["target"] for x in missions}),
            "categories": sorted({x["category"] for x in missions}),
            "decades": sorted({int(x["launch_date"][:4])//10*10 for x in missions}),
            "countries": sorted({x["country"] for x in self._payload["agencies"]}),
            "agency_types": sorted({x["type"] for x in self._payload["agencies"]}),
        }

    def mission_statistics(self) -> dict[str, int]:
        missions=self._payload["missions"]
        return {"total":len(missions),"past":sum(x["status"] in {"completed","failed","cancelled"} for x in missions),"active":sum(x["status"]=="active" for x in missions),"future":sum(x["status"] in {"planned","proposed"} for x in missions)}

    def sources(self) -> list[dict[str, Any]]:
        return self._payload["sources"]

    def sync_status(self) -> dict[str, Any]:
        report_path = self.data_root / "reports" / "latest-sync.json"
        if not report_path.exists():
            return {
                "status": "never_run",
                "message": "The knowledge sync pipeline has not run yet.",
            }
        return self._load_json(report_path)

    def source_registry(self) -> list[dict[str, Any]]:
        source_dir = self.data_root / "ingestion_sources"
        records: list[dict[str, Any]] = []
        if not source_dir.exists():
            return records
        for path in sorted(source_dir.glob("*.json")):
            payload = self._load_json(path)
            records.extend(payload if isinstance(payload, list) else [payload])
        return records

    def quality_summary(self) -> dict[str, Any]:
        missions = self._payload["missions"]
        agencies = {
            item["id"]: item
            for item in self._payload["agencies"]
        }
        links = [
            self._resolve_mission_link(item, agencies)
            for item in missions
        ]
        with_source_url = sum(
            link["kind"] == "mission"
            for link in links
        )
        with_agency_fallback = sum(
            link["kind"] == "agency"
            for link in links
        )
        unavailable_links = sum(
            link["kind"] == "unavailable"
            for link in links
        )
        with_verification = sum(bool(item.get("last_verified_at_utc")) for item in missions)
        official_confidence = sum(item.get("data_confidence") == "official" for item in missions)
        return {
            "mission_count": len(missions),
            "with_source_url": with_source_url,
            "with_agency_fallback": with_agency_fallback,
            "unavailable_links": unavailable_links,
            "with_verification_timestamp": with_verification,
            "official_confidence": official_confidence,
            "source_coverage_percent": round(with_source_url / len(missions) * 100, 2) if missions else 0,
            "verification_coverage_percent": round(with_verification / len(missions) * 100, 2) if missions else 0,
        }
