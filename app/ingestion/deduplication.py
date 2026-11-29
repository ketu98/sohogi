from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any


def normalized_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def mission_key(mission: dict[str, Any]) -> str:
    name = normalized_name(mission.get("name", ""))
    launch_year = str(mission.get("launch_date", ""))[:4]
    target = normalized_name(mission.get("target", ""))
    return f"{name}|{launch_year}|{target}"


def similarity(left: dict[str, Any], right: dict[str, Any]) -> float:
    name_score = SequenceMatcher(
        None,
        normalized_name(left.get("name", "")),
        normalized_name(right.get("name", "")),
    ).ratio()

    target_score = SequenceMatcher(
        None,
        normalized_name(left.get("target", "")),
        normalized_name(right.get("target", "")),
    ).ratio()

    left_year = str(left.get("launch_date", ""))[:4]
    right_year = str(right.get("launch_date", ""))[:4]
    year_score = 1.0 if left_year == right_year and left_year else 0.0

    return name_score * 0.72 + target_score * 0.18 + year_score * 0.10


def choose_preferred(
    existing: dict[str, Any],
    incoming: dict[str, Any],
) -> dict[str, Any]:
    trust_rank = {
        "official": 3,
        "intergovernmental": 2,
        "supplemental": 1,
    }

    existing_rank = trust_rank.get(existing.get("trust_level", ""), 0)
    incoming_rank = trust_rank.get(incoming.get("trust_level", ""), 0)

    if incoming_rank > existing_rank:
        preferred, fallback = incoming, existing
    else:
        preferred, fallback = existing, incoming

    merged = dict(fallback)
    merged.update(
        {
            key: value
            for key, value in preferred.items()
            if value not in (None, "", [], {})
        }
    )

    provenance = list(
        {
            item["source_id"]: item
            for item in (
                existing.get("provenance", [])
                + incoming.get("provenance", [])
                + [
                    {
                        "source_id": existing.get("source_id"),
                        "source_url": existing.get("source_url"),
                        "verified_at_utc": existing.get("last_verified_at_utc"),
                    },
                    {
                        "source_id": incoming.get("source_id"),
                        "source_url": incoming.get("source_url"),
                        "verified_at_utc": incoming.get("last_verified_at_utc"),
                    },
                ]
            )
            if item.get("source_id")
        }.values()
    )

    merged["provenance"] = provenance
    return merged


def deduplicate(
    records: list[dict[str, Any]],
    similarity_threshold: float = 0.91,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    unique: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    exact_index: dict[str, int] = {}

    for record in records:
        key = mission_key(record)

        if key in exact_index:
            index = exact_index[key]
            previous = unique[index]
            unique[index] = choose_preferred(previous, record)
            duplicates.append(
                {
                    "reason": "exact_key",
                    "kept_id": unique[index].get("id"),
                    "incoming_id": record.get("id"),
                    "score": 1.0,
                }
            )
            continue

        matched_index: int | None = None
        matched_score = 0.0

        for index, candidate in enumerate(unique):
            score = similarity(candidate, record)
            if score >= similarity_threshold and score > matched_score:
                matched_index = index
                matched_score = score

        if matched_index is not None:
            previous = unique[matched_index]
            unique[matched_index] = choose_preferred(previous, record)
            duplicates.append(
                {
                    "reason": "fuzzy_match",
                    "kept_id": unique[matched_index].get("id"),
                    "incoming_id": record.get("id"),
                    "score": round(matched_score, 4),
                }
            )
        else:
            exact_index[key] = len(unique)
            unique.append(record)

    return unique, duplicates
