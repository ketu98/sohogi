import re
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def modules():
    return json.loads(
        (ROOT / "app/data/advanced_learning_modules.json")
        .read_text(encoding="utf-8")
    )


def test_every_advanced_module_is_a_full_lesson():
    records = modules()
    assert len(records) >= 12

    for module in records:
        assert len(module["chapters"]) >= 4
        assert module["visual_type"]
        assert module["summary_box"]
        assert module["duration_minutes"] >= 30

        for chapter in module["chapters"]:
            assert chapter["title"]
            assert (
                chapter.get("paragraphs")
                or chapter.get("comparison")
            )


def test_key_modules_have_detailed_engineering_content():
    by_id = {item["id"]: item for item in modules()}

    assert len(by_id["celestial-bodies"]["chapters"]) >= 6
    assert len(by_id["orbital-mechanics"]["chapters"]) >= 6
    assert len(by_id["rocket-anatomy"]["chapters"]) >= 6
    assert len(by_id["propellants"]["chapters"]) >= 6
    assert len(by_id["engine-makeup"]["chapters"]) >= 6
    assert len(by_id["mission-case-study"]["chapters"]) >= 7


def test_reader_assets_reference_new_version():
    template = (
        ROOT / "app/templates/advanced-space-academy.html"
    ).read_text(encoding="utf-8")

    assert re.search(r"advanced-academy\.css\?v=\d+\.\d+\.\d+", template)
    assert re.search(r"advanced-academy\.js\?v=\d+\.\d+\.\d+", template)
    assert 'class="lesson-reader"' in template
    assert 'id="dChapters"' in template
