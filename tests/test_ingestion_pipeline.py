from pathlib import Path

from app.ingestion.deduplication import deduplicate
from app.ingestion.pipeline import KnowledgeSyncPipeline
from app.ingestion.validation import validate_catalogue


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_dry_run_discovers_records(tmp_path) -> None:
    pipeline = KnowledgeSyncPipeline(PROJECT_ROOT)
    # keep test reports out of app/data/reports (the pipeline needs them inside the project)
    pipeline.report_root = PROJECT_ROOT / ".test-reports" / tmp_path.name
    pipeline.report_root.mkdir(parents=True, exist_ok=True)
    result = pipeline.run(apply=False)

    assert result.discovered_count >= 10
    assert result.normalized_count >= 10
    assert result.accepted_count >= 10
    assert result.applied is False


def test_deduplication_merges_same_mission() -> None:
    records = [
        {
            "id": "mission-a",
            "name": "Test Mission",
            "launch_date": "2026-01-01",
            "target": "Moon",
            "trust_level": "curated",
            "source_id": "one",
            "source_url": "https://example.com/one",
        },
        {
            "id": "mission-b",
            "name": "Test Mission",
            "launch_date": "2026-02-01",
            "target": "Moon",
            "trust_level": "official",
            "source_id": "two",
            "source_url": "https://example.com/two",
        },
    ]

    unique, duplicates = deduplicate(records)

    assert len(unique) == 1
    assert len(duplicates) == 1
    assert unique[0]["trust_level"] == "official"


def test_validation_rejects_missing_source() -> None:
    accepted, rejected, issues = validate_catalogue(
        [
            {
                "id": "invalid",
                "name": "Invalid",
                "agency_ids": ["nasa"],
                "status": "active",
                "launch_date": "2026-01-01",
                "target": "Moon",
                "category": "orbiter",
                "summary": "A sufficiently long mission summary for validation.",
                "source_id": "test",
                "source_url": "",
            }
        ],
        {"nasa"},
    )

    assert not accepted
    assert rejected
    assert any(issue.code == "required_field_missing" for issue in issues)
