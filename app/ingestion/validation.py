from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

from app.ingestion.models import ValidationIssue


REQUIRED_FIELDS = [
    "id",
    "name",
    "agency_ids",
    "status",
    "launch_date",
    "target",
    "category",
    "summary",
    "source_id",
    "source_url",
]

VALID_STATUSES = {
    "active",
    "completed",
    "planned",
    "proposed",
    "failed",
    "cancelled",
}


def validate_mission(
    mission: dict[str, Any],
    known_agency_ids: set[str],
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    record_id = mission.get("id")
    source_id = mission.get("source_id")

    for field in REQUIRED_FIELDS:
        if mission.get(field) in (None, "", []):
            issues.append(
                ValidationIssue(
                    level="error",
                    code="required_field_missing",
                    message=f"Required field '{field}' is missing.",
                    record_id=record_id,
                    source_id=source_id,
                    field=field,
                )
            )

    if mission.get("status") not in VALID_STATUSES:
        issues.append(
            ValidationIssue(
                level="error",
                code="invalid_status",
                message=f"Unsupported mission status: {mission.get('status')}",
                record_id=record_id,
                source_id=source_id,
                field="status",
            )
        )

    launch_date = str(mission.get("launch_date", ""))
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", launch_date):
        issues.append(
            ValidationIssue(
                level="error",
                code="invalid_launch_date",
                message="launch_date must use YYYY-MM-DD.",
                record_id=record_id,
                source_id=source_id,
                field="launch_date",
            )
        )
    else:
        try:
            datetime.fromisoformat(launch_date)
        except ValueError:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="invalid_calendar_date",
                    message=f"Invalid calendar date: {launch_date}",
                    record_id=record_id,
                    source_id=source_id,
                    field="launch_date",
                )
            )

    source_url = str(mission.get("source_url", ""))
    parsed = urlparse(source_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        issues.append(
            ValidationIssue(
                level="error",
                code="invalid_source_url",
                message="source_url must be an absolute HTTP(S) URL.",
                record_id=record_id,
                source_id=source_id,
                field="source_url",
            )
        )

    for agency_id in mission.get("agency_ids", []):
        if agency_id not in known_agency_ids:
            issues.append(
                ValidationIssue(
                    level="warning",
                    code="unknown_agency",
                    message=f"Agency '{agency_id}' is not present in the registry.",
                    record_id=record_id,
                    source_id=source_id,
                    field="agency_ids",
                )
            )

    if len(str(mission.get("summary", ""))) < 30:
        issues.append(
            ValidationIssue(
                level="warning",
                code="short_summary",
                message="Mission summary is unusually short.",
                record_id=record_id,
                source_id=source_id,
                field="summary",
            )
        )

    if not mission.get("importance"):
        issues.append(
            ValidationIssue(
                level="warning",
                code="importance_missing",
                message="No scientific or historical importance statement is available.",
                record_id=record_id,
                source_id=source_id,
                field="importance",
            )
        )

    return issues


def validate_catalogue(
    missions: list[dict[str, Any]],
    known_agency_ids: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[ValidationIssue]]:
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    all_issues: list[ValidationIssue] = []
    seen_ids: set[str] = set()

    for mission in missions:
        issues = validate_mission(mission, known_agency_ids)

        if mission.get("id") in seen_ids:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="duplicate_id",
                    message=f"Duplicate mission id: {mission.get('id')}",
                    record_id=mission.get("id"),
                    source_id=mission.get("source_id"),
                    field="id",
                )
            )

        seen_ids.add(mission.get("id", ""))
        all_issues.extend(issues)

        if any(issue.level == "error" for issue in issues):
            rejected.append(mission)
        else:
            accepted.append(mission)

    return accepted, rejected, all_issues
