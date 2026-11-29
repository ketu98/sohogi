from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.ingestion.connectors.base import SourceConnector
from app.ingestion.models import RawRecord, SourceDescriptor


def _extract_path(payload: Any, dotted_path: str | None) -> Any:
    if not dotted_path:
        return payload

    current = payload
    for part in dotted_path.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


class FileConnector(SourceConnector):
    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root

    def fetch(self, source: SourceDescriptor) -> list[RawRecord]:
        if not source.snapshot_path:
            raise ValueError(f"Source {source.id} does not define snapshot_path.")

        path = self.project_root / source.snapshot_path
        if not path.exists():
            raise FileNotFoundError(f"Snapshot not found: {path}")

        payload = json.loads(path.read_text(encoding="utf-8"))
        records = _extract_path(payload, source.record_path)

        if isinstance(records, dict):
            records = [records]
        if not isinstance(records, list):
            raise ValueError(
                f"Source {source.id} record_path did not resolve to a list or object."
            )

        fetched_at = datetime.now(timezone.utc).isoformat()
        output: list[RawRecord] = []

        for index, item in enumerate(records):
            if not isinstance(item, dict):
                continue

            record_id = str(
                item.get("source_record_id")
                or item.get("id")
                or item.get("slug")
                or index
            )

            output.append(
                RawRecord(
                    source_id=source.id,
                    source_record_id=record_id,
                    payload=item,
                    fetched_at_utc=fetched_at,
                    source_url=source.official_url,
                    trust_level=source.trust_level,
                )
            )

        return output
