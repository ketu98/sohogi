from pathlib import Path

from app.services.organizations import OrganizationService


ROOT = Path(__file__).resolve().parents[1]


def service() -> OrganizationService:
    return OrganizationService(ROOT / "app" / "data")


def test_registry_contains_broad_ecosystem_categories() -> None:
    records = service().organizations()
    types = {item["organization_type"] for item in records}

    assert "commercial_company" in types
    assert "aerospace_contractor" in types
    assert "research_laboratory" in types
    assert "university" in types
    assert "regulator" in types


def test_private_launch_providers_are_searchable() -> None:
    records = service().organizations(role="launch_provider")
    ids = {item["id"] for item in records}

    assert "spacex" in ids
    assert "blue-origin" in ids
    assert "rocket-lab" in ids
    assert "firefly-aerospace" in ids


def test_indian_commercial_ecosystem_entities_exist() -> None:
    ids = {item["id"] for item in service().organizations()}

    assert "in-space" in ids
    assert "nsil" in ids
    assert "iia" in ids
    assert "iisc" in ids


def test_research_organizations_are_filterable() -> None:
    records = service().organizations(
        organization_type="research_laboratory"
    )
    ids = {item["id"] for item in records}

    assert "jpl" in ids
    assert "johns-hopkins-apl" in ids


def test_statistics_match_loaded_records() -> None:
    records = service().organizations()
    stats = service().statistics()

    assert stats["organization_count"] == len(records)
    assert stats["organization_count"] >= 45
    assert stats["role_count"] >= 15
