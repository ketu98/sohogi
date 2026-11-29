from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.ingestion.models import SourceDescriptor


class SourceRegistry:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def all(self) -> list[SourceDescriptor]:
        sources: list[SourceDescriptor] = []

        for path in sorted(self.directory.glob("*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            entries = payload if isinstance(payload, list) else [payload]

            for item in entries:
                sources.append(SourceDescriptor(**item))

        return sources

    def enabled(
        self,
        selected_source_ids: set[str] | None = None,
    ) -> list[SourceDescriptor]:
        sources = [source for source in self.all() if source.enabled]

        if selected_source_ids:
            sources = [
                source
                for source in sources
                if source.id in selected_source_ids
            ]

        return sources

    def as_dicts(self) -> list[dict[str, Any]]:
        return [
            {
                "id": source.id,
                "name": source.name,
                "organization": source.organization,
                "source_type": source.source_type,
                "official_url": source.official_url,
                "connector": source.connector,
                "enabled": source.enabled,
                "trust_level": source.trust_level,
                "refresh_interval_hours": source.refresh_interval_hours,
                "snapshot_path": source.snapshot_path,
                "feed_url": source.feed_url,
                "record_path": source.record_path,
                "notes": source.notes,
            }
            for source in self.all()
        ]
