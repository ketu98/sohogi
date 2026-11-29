from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.ingestion.connectors import (
    FileConnector,
    HttpJsonConnector,
    ManifestConnector,
)
from app.ingestion.deduplication import deduplicate, mission_key
from app.ingestion.models import SyncResult
from app.ingestion.normalization import normalize_mission
from app.ingestion.registry import SourceRegistry
from app.ingestion.validation import validate_catalogue


class KnowledgeSyncPipeline:
    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root
        self.data_root = project_root / "app" / "data"
        self.registry = SourceRegistry(
            self.data_root / "ingestion_sources"
        )
        self.report_root = self.data_root / "reports"
        self.report_root.mkdir(parents=True, exist_ok=True)

        self.connectors = {
            "file": FileConnector(project_root),
            "manifest": ManifestConnector(project_root),
            "http_json": HttpJsonConnector(),
        }

    def _read_json(self, path: Path, default: Any) -> Any:
        if not path.exists():
            return default
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_json(self, path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def _existing_missions(self) -> list[dict[str, Any]]:
        mission_dir = self.data_root / "missions"
        missions: list[dict[str, Any]] = []

        for path in sorted(mission_dir.glob("*.json")):
            payload = self._read_json(path, [])
            missions.extend(payload if isinstance(payload, list) else [payload])

        return missions

    def _existing_agencies(self) -> list[dict[str, Any]]:
        agency_dir = self.data_root / "agencies"
        return [
            self._read_json(path, {})
            for path in sorted(agency_dir.glob("*.json"))
        ]

    def _content_hash(self, mission: dict[str, Any]) -> str:
        stable = {
            key: value
            for key, value in mission.items()
            if key not in {
                "last_verified_at_utc",
                "source_fetched_at_utc",
                "provenance",
            }
        }
        return hashlib.sha256(
            json.dumps(
                stable,
                sort_keys=True,
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()

    def _merge(
        self,
        existing: list[dict[str, Any]],
        incoming: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], dict[str, int]]:
        merged_by_key = {
            mission_key(item): dict(item)
            for item in existing
        }

        inserted = 0
        updated = 0
        unchanged = 0

        for mission in incoming:
            key = mission_key(mission)
            previous = merged_by_key.get(key)

            if previous is None:
                inserted += 1
                merged_by_key[key] = mission
                continue

            previous_hash = self._content_hash(previous)
            incoming_hash = self._content_hash(mission)

            if previous_hash == incoming_hash:
                unchanged += 1
                continue

            updated += 1
            merged = dict(previous)
            merged.update(
                {
                    field: value
                    for field, value in mission.items()
                    if value not in (None, "", [], {})
                }
            )
            merged["provenance"] = list(
                {
                    item.get("source_id"): item
                    for item in (
                        previous.get("provenance", [])
                        + [
                            {
                                "source_id": previous.get("source_id"),
                                "source_url": previous.get("source_url"),
                                "verified_at_utc": previous.get(
                                    "last_verified_at_utc"
                                ),
                            },
                            {
                                "source_id": mission.get("source_id"),
                                "source_url": mission.get("source_url"),
                                "verified_at_utc": mission.get(
                                    "last_verified_at_utc"
                                ),
                            },
                        ]
                    )
                    if item.get("source_id")
                }.values()
            )
            merged_by_key[key] = merged

        result = sorted(
            merged_by_key.values(),
            key=lambda item: (
                item.get("launch_date", ""),
                item.get("name", "").lower(),
            ),
        )

        return result, {
            "inserted": inserted,
            "updated": updated,
            "unchanged": unchanged,
        }

    def _write_mission_partitions(
        self,
        missions: list[dict[str, Any]],
    ) -> None:
        mission_dir = self.data_root / "missions"
        mission_dir.mkdir(parents=True, exist_ok=True)

        for path in mission_dir.glob("*.json"):
            path.unlink()

        partitions: dict[str, list[dict[str, Any]]] = {}

        for mission in missions:
            year = int(str(mission["launch_date"])[:4])
            decade = f"{year // 10 * 10}s"
            partitions.setdefault(decade, []).append(mission)

        for decade, records in sorted(partitions.items()):
            self._write_json(
                mission_dir / f"{decade}.json",
                records,
            )

    def run(
        self,
        *,
        apply: bool = False,
        selected_source_ids: set[str] | None = None,
        allow_network_failure: bool = True,
    ) -> SyncResult:
        started = datetime.now(timezone.utc)
        result = SyncResult.empty()
        result.started_at_utc = started.isoformat()
        result.applied = apply

        raw_records = []
        normalized_records = []

        for source in self.registry.enabled(selected_source_ids):
            connector = self.connectors.get(source.connector)
            source_result = {
                "source_id": source.id,
                "name": source.name,
                "connector": source.connector,
                "status": "pending",
                "record_count": 0,
                "official_url": source.official_url,
            }

            if connector is None:
                source_result["status"] = "failed"
                source_result["error"] = (
                    f"Unknown connector '{source.connector}'."
                )
                result.errors.append(
                    {
                        "source_id": source.id,
                        "message": source_result["error"],
                    }
                )
                result.source_results.append(source_result)
                continue

            try:
                fetched = connector.fetch(source)
                raw_records.extend(fetched)
                source_result["status"] = "success"
                source_result["record_count"] = len(fetched)

                for record in fetched:
                    normalized_records.append(
                        normalize_mission(record, source)
                    )
            except Exception as exc:
                source_result["status"] = "failed"
                source_result["error"] = str(exc)
                issue = {
                    "source_id": source.id,
                    "message": str(exc),
                }

                if source.connector == "http_json" and allow_network_failure:
                    result.warnings.append(issue)
                else:
                    result.errors.append(issue)

            result.source_results.append(source_result)

        result.discovered_count = len(raw_records)
        result.normalized_count = len(normalized_records)

        deduplicated, duplicate_report = deduplicate(normalized_records)
        result.duplicate_count = len(duplicate_report)

        agencies = self._existing_agencies()
        agency_ids = {
            agency.get("id")
            for agency in agencies
            if agency.get("id")
        }

        accepted, rejected, issues = validate_catalogue(
            deduplicated,
            agency_ids,
        )

        result.accepted_count = len(accepted)
        result.rejected_count = len(rejected)
        result.warnings.extend(
            issue.as_dict()
            for issue in issues
            if issue.level == "warning"
        )
        result.errors.extend(
            issue.as_dict()
            for issue in issues
            if issue.level == "error"
        )

        existing = self._existing_missions()
        merged, merge_stats = self._merge(existing, accepted)

        result.inserted_count = merge_stats["inserted"]
        result.updated_count = merge_stats["updated"]
        result.unchanged_count = merge_stats["unchanged"]

        timestamp = started.strftime("%Y%m%dT%H%M%SZ")
        staging_path = self.report_root / f"staging-{timestamp}.json"
        validation_path = (
            self.report_root / f"validation-{timestamp}.json"
        )
        duplicate_path = (
            self.report_root / f"duplicates-{timestamp}.json"
        )
        sync_path = self.report_root / f"sync-{timestamp}.json"

        self._write_json(staging_path, accepted)
        self._write_json(
            validation_path,
            {
                "accepted_count": len(accepted),
                "rejected_count": len(rejected),
                "issues": [issue.as_dict() for issue in issues],
                "rejected_records": rejected,
            },
        )
        self._write_json(duplicate_path, duplicate_report)

        result.output_paths.update(
            {
                "staging": str(staging_path.relative_to(self.project_root)),
                "validation": str(
                    validation_path.relative_to(self.project_root)
                ),
                "duplicates": str(
                    duplicate_path.relative_to(self.project_root)
                ),
            }
        )

        blocking_errors = [
            error
            for error in result.errors
            if error.get("code") != "unknown_agency"
        ]

        if apply and not blocking_errors:
            self._write_mission_partitions(merged)
            result.output_paths["catalogue"] = (
                "app/data/missions/*.json"
            )
        elif apply and blocking_errors:
            result.applied = False
            result.errors.append(
                {
                    "code": "apply_aborted",
                    "message": (
                        "Catalogue was not modified because validation "
                        "reported blocking errors."
                    ),
                }
            )

        completed = datetime.now(timezone.utc)
        result.completed_at_utc = completed.isoformat()

        self._write_json(sync_path, result.as_dict())
        self._write_json(
            self.report_root / "latest-sync.json",
            result.as_dict(),
        )
        result.output_paths["sync"] = str(
            sync_path.relative_to(self.project_root)
        )

        return result
