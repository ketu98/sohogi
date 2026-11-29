from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(slots=True)
class SourceDescriptor:
    id: str
    name: str
    organization: str
    source_type: str
    official_url: str
    connector: str
    enabled: bool = True
    trust_level: str = "official"
    refresh_interval_hours: int = 168
    snapshot_path: str | None = None
    feed_url: str | None = None
    record_path: str | None = None
    notes: str = ""
    field_mapping: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class RawRecord:
    source_id: str
    source_record_id: str
    payload: dict[str, Any]
    fetched_at_utc: str
    source_url: str
    trust_level: str = "official"


@dataclass(slots=True)
class ValidationIssue:
    level: str
    code: str
    message: str
    record_id: str | None = None
    source_id: str | None = None
    field: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "code": self.code,
            "message": self.message,
            "record_id": self.record_id,
            "source_id": self.source_id,
            "field": self.field,
        }


@dataclass(slots=True)
class SyncResult:
    started_at_utc: str
    completed_at_utc: str
    applied: bool
    source_results: list[dict[str, Any]]
    discovered_count: int
    normalized_count: int
    accepted_count: int
    rejected_count: int
    inserted_count: int
    updated_count: int
    unchanged_count: int
    duplicate_count: int
    warnings: list[dict[str, Any]]
    errors: list[dict[str, Any]]
    output_paths: dict[str, str]

    @classmethod
    def empty(cls) -> "SyncResult":
        now = datetime.now(timezone.utc).isoformat()
        return cls(
            started_at_utc=now,
            completed_at_utc=now,
            applied=False,
            source_results=[],
            discovered_count=0,
            normalized_count=0,
            accepted_count=0,
            rejected_count=0,
            inserted_count=0,
            updated_count=0,
            unchanged_count=0,
            duplicate_count=0,
            warnings=[],
            errors=[],
            output_paths={},
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "started_at_utc": self.started_at_utc,
            "completed_at_utc": self.completed_at_utc,
            "applied": self.applied,
            "source_results": self.source_results,
            "discovered_count": self.discovered_count,
            "normalized_count": self.normalized_count,
            "accepted_count": self.accepted_count,
            "rejected_count": self.rejected_count,
            "inserted_count": self.inserted_count,
            "updated_count": self.updated_count,
            "unchanged_count": self.unchanged_count,
            "duplicate_count": self.duplicate_count,
            "warnings": self.warnings,
            "errors": self.errors,
            "output_paths": self.output_paths,
        }
