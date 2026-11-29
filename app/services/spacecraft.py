from __future__ import annotations
import json
from pathlib import Path
from typing import Any

class SpacecraftService:
    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root
        self._records = self._load()

    def _load(self) -> list[dict[str, Any]]:
        directory = self.data_root / "spacecraft"
        if not directory.exists():
            return []
        return [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(directory.glob("*.json"))
        ]

    def spacecraft(self, operator_id: str | None = None) -> list[dict[str, Any]]:
        return [
            dict(item)
            for item in self._records
            if not operator_id or operator_id in item.get("operator_ids", [])
        ]

    def statistics(self) -> dict[str, int]:
        return {
            "spacecraft_count": len(self._records),
            "active_count": sum(item.get("status") == "active" for item in self._records),
        }
