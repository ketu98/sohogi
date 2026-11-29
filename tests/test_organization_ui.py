from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_organization_page_uses_shared_catalogue() -> None:
    html = (ROOT / "app/templates/organizations.html").read_text(encoding="utf-8")
    assert "/static/css/database.css?v=" in html
    assert "/static/js/catalog.js?v=" in html
    assert "organizations-page" in html
    assert "organization-card" in html
    assert "data-grid" in html


def test_catalogue_script_hides_filtered_cards() -> None:
    js = (ROOT / "app/static/js/catalog.js").read_text(encoding="utf-8")
    assert "card.hidden = !ok" in js
