import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_organization_page_loads_versioned_stylesheet() -> None:
    html = (ROOT / "app/templates/organizations.html").read_text(encoding="utf-8")
    assert re.search(r'/static/organizations\.css\?v=\d+\.\d+\.\d+', html)
    assert 'class="organizations-page"' in html
    assert 'class="organization-card"' in html


def test_organization_styles_define_card_grid() -> None:
    css = (ROOT / "app/static/organizations.css").read_text(encoding="utf-8")
    assert '.organizations-page .organization-grid' in css
    assert 'display: grid !important' in css
    assert '.organizations-page .organization-card' in css
    assert 'text-decoration: none !important' in css
