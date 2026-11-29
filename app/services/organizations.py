from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class OrganizationService:
    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root
        self._organizations = self._load_directory(
            data_root / "organizations"
        )
        relationship_path = data_root / "organization_relationships.json"
        self._relationships = (
            json.loads(relationship_path.read_text(encoding="utf-8"))
            if relationship_path.exists()
            else []
        )

    def _load_directory(
        self,
        directory: Path,
    ) -> list[dict[str, Any]]:
        if not directory.exists():
            return []
        return [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(directory.glob("*.json"))
        ]

    def organizations(
        self,
        *,
        organization_type: str | None = None,
        role: str | None = None,
        sector: str | None = None,
        region: str | None = None,
        country: str | None = None,
        space_relevance: str | None = None,
        status: str | None = None,
        query: str | None = None,
        featured_only: bool = False,
    ) -> list[dict[str, Any]]:
        normalized_query = (query or "").strip().lower()
        results: list[dict[str, Any]] = []

        for organization in self._organizations:
            if organization_type and (
                organization.get("organization_type") != organization_type
            ):
                continue
            if role and role not in organization.get("roles", []):
                continue
            if sector and sector not in organization.get("sectors", []):
                continue
            if region and organization.get("region") != region:
                continue
            if country and organization.get("country") != country:
                continue
            if space_relevance and organization.get("space_relevance", "direct") != space_relevance:
                continue
            if status and organization.get("status") != status:
                continue
            if featured_only and not organization.get("featured"):
                continue

            if normalized_query:
                haystack = " ".join(
                    [
                        organization.get("name", ""),
                        organization.get("short_name", ""),
                        organization.get("country", ""),
                        organization.get("region", ""),
                        organization.get("space_relevance", ""),
                        organization.get("summary", ""),
                        " ".join(organization.get("roles", [])),
                        " ".join(organization.get("sectors", [])),
                    ]
                ).lower()
                if normalized_query not in haystack:
                    continue

            item = dict(organization)
            item["relationships"] = self.relationships_for(
                organization["id"]
            )
            results.append(item)

        return sorted(
            results,
            key=lambda item: (
                not item.get("featured", False),
                item.get("short_name", "").lower(),
            ),
        )

    def organization(
        self,
        organization_id: str,
    ) -> dict[str, Any] | None:
        return next(
            (
                item
                for item in self.organizations()
                if item["id"] == organization_id
            ),
            None,
        )

    def relationships_for(
        self,
        organization_id: str,
    ) -> list[dict[str, Any]]:
        return [
            dict(item)
            for item in self._relationships
            if (
                item.get("source_id") == organization_id
                or (
                    item.get("target_type") == "organization"
                    and item.get("target_id") == organization_id
                )
            )
        ]

    def statistics(self) -> dict[str, Any]:
        organizations = self._organizations
        roles = {
            role
            for organization in organizations
            for role in organization.get("roles", [])
        }
        sectors = {
            sector
            for organization in organizations
            for sector in organization.get("sectors", [])
        }
        countries = {
            organization.get("country")
            for organization in organizations
            if organization.get("country")
        }
        return {
            "organization_count": len(organizations),
            "commercial_count": sum(
                item.get("organization_type") in {
                    "commercial_company",
                    "aerospace_contractor",
                    "joint_venture",
                    "government_owned_company",
                }
                for item in organizations
            ),
            "research_count": sum(
                item.get("organization_type") in {
                    "research_laboratory",
                    "research_institute",
                    "intergovernmental_research_organization",
                    "university",
                }
                for item in organizations
            ),
            "role_count": len(roles),
            "sector_count": len(sectors),
            "country_count": len(countries),
            "direct_count": sum(item.get("space_relevance", "direct") == "direct" for item in organizations),
            "supporting_count": sum(item.get("space_relevance") == "supporting" for item in organizations),
            "enabling_count": sum(item.get("space_relevance") == "enabling" for item in organizations),
            "india_count": sum(item.get("country") == "India" for item in organizations),
            "global_pack_count": len({item.get("country") for item in organizations if item.get("country")}),
            "featured_count": sum(
                bool(item.get("featured"))
                for item in organizations
            ),
        }

    def filter_options(self) -> dict[str, list[str]]:
        return {
            "types": sorted(
                {
                    item.get("organization_type")
                    for item in self._organizations
                    if item.get("organization_type")
                }
            ),
            "roles": sorted(
                {
                    role
                    for item in self._organizations
                    for role in item.get("roles", [])
                }
            ),
            "sectors": sorted(
                {
                    sector
                    for item in self._organizations
                    for sector in item.get("sectors", [])
                }
            ),
            "countries": sorted({item.get("country") for item in self._organizations if item.get("country")}),
            "relevance_levels": ["direct", "supporting", "enabling"],
            "regions": sorted(
                {
                    item.get("region")
                    for item in self._organizations
                    if item.get("region")
                }
            ),
        }
