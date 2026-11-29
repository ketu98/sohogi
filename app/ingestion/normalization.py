from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Any

from app.ingestion.models import RawRecord, SourceDescriptor


STATUS_MAP = {
    "ongoing": "active",
    "operational": "active",
    "in operation": "active",
    "current": "active",
    "launched": "active",
    "complete": "completed",
    "successful": "completed",
    "ended": "completed",
    "retired": "completed",
    "upcoming": "planned",
    "future": "planned",
    "scheduled": "planned",
    "development": "planned",
    "concept": "proposed",
    "study": "proposed",
    "failure": "failed",
    "lost": "failed",
    "canceled": "cancelled",
    "cancelled": "cancelled",
}

VALID_STATUSES = {
    "active",
    "completed",
    "planned",
    "proposed",
    "failed",
    "cancelled",
}


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_value.lower()).strip("-")
    return slug or "mission"


def normalize_status(value: Any) -> str:
    raw = str(value or "").strip().lower()
    if raw in VALID_STATUSES:
        return raw
    return STATUS_MAP.get(raw, "proposed")


def normalize_launch_date(value: Any, fallback_year: Any = None) -> str:
    raw = str(value or "").strip()

    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return raw

    if re.fullmatch(r"\d{4}-\d{2}", raw):
        return raw + "-01"

    if re.fullmatch(r"\d{4}", raw):
        return raw + "-01-01"

    year_match = re.search(r"(19|20)\d{2}", raw)
    if year_match:
        return year_match.group(0) + "-01-01"

    if fallback_year and str(fallback_year).isdigit():
        return str(fallback_year) + "-01-01"

    return date.today().isoformat()


def map_value(payload: dict[str, Any], mapping: dict[str, str], field: str) -> Any:
    source_field = mapping.get(field, field)
    current: Any = payload

    for part in source_field.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None

    return current


def normalize_agency_ids(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        parts = re.split(r"[,;/|]", value)
        return [slugify(part) for part in parts if part.strip()]
    if isinstance(value, list):
        output: list[str] = []
        for item in value:
            if isinstance(item, dict):
                name = item.get("id") or item.get("short_name") or item.get("name")
            else:
                name = item
            if name:
                output.append(slugify(str(name)))
        return list(dict.fromkeys(output))
    return []


def normalize_mission(
    record: RawRecord,
    source: SourceDescriptor,
) -> dict[str, Any]:
    payload = record.payload
    mapping = source.field_mapping

    name = str(map_value(payload, mapping, "name") or "").strip()
    source_id = str(
        map_value(payload, mapping, "source_record_id")
        or record.source_record_id
    )

    mission_id = str(
        map_value(payload, mapping, "id")
        or slugify(name)
        or slugify(f"{source.id}-{source_id}")
    )

    agency_ids = normalize_agency_ids(
        map_value(payload, mapping, "agency_ids")
        or map_value(payload, mapping, "agency")
    )
    partner_ids = normalize_agency_ids(
        map_value(payload, mapping, "partner_agency_ids")
    )

    launch_date = normalize_launch_date(
        map_value(payload, mapping, "launch_date"),
        map_value(payload, mapping, "launch_year"),
    )

    official_url = str(
        map_value(payload, mapping, "official_url")
        or record.source_url
    ).strip()

    normalized = {
        "id": mission_id,
        "name": name,
        "agency_ids": agency_ids,
        "partner_agency_ids": partner_ids,
        "status": normalize_status(map_value(payload, mapping, "status")),
        "launch_date": launch_date,
        "launch_window": str(
            map_value(payload, mapping, "launch_window") or ""
        ).strip(),
        "target": str(
            map_value(payload, mapping, "target") or "Unknown"
        ).strip(),
        "category": slugify(
            str(map_value(payload, mapping, "category") or "space-mission")
        ),
        "summary": str(
            map_value(payload, mapping, "summary") or ""
        ).strip(),
        "importance": str(
            map_value(payload, mapping, "importance")
            or map_value(payload, mapping, "objectives")
            or ""
        ).strip(),
        "launch_vehicle": str(
            map_value(payload, mapping, "launch_vehicle") or ""
        ).strip(),
        "official_url": official_url,
        "source": source.name,
        "source_id": source.id,
        "source_record_id": source_id,
        "source_url": record.source_url,
        "source_fetched_at_utc": record.fetched_at_utc,
        "trust_level": record.trust_level,
        "data_confidence": (
            "official"
            if record.trust_level == "official"
            else "supplemental"
        ),
        "last_verified_at_utc": record.fetched_at_utc,
    }

    if isinstance(map_value(payload, mapping, "timeline"), list):
        normalized["timeline"] = map_value(payload, mapping, "timeline")

    if isinstance(map_value(payload, mapping, "instruments"), list):
        normalized["instruments"] = map_value(payload, mapping, "instruments")

    return normalized
