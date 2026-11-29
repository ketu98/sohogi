from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_template_contains_launch_system_navigation_and_cards() -> None:
    html = (ROOT / 'app/templates/v8-command-center.html').read_text(encoding='utf-8')
    assert '/launch-vehicles-view' in html
    assert '/engines-view' in html
    assert 'LAUNCH SYSTEMS' in html
    assert 'featured_launch_vehicles' in html
    assert 'featured_engines' in html


def test_dashboard_home_provides_launch_system_context() -> None:
    main = (ROOT / 'app/main.py').read_text(encoding='utf-8')
    assert 'launch_statistics' in main
    assert 'featured_launch_vehicles' in main
    assert 'featured_engines' in main
