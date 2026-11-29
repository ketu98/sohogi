from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]




def test_learning_hub_assets_exist() -> None:
    assert (ROOT / "app" / "data" / "learning_topics.json").exists()
    assert (ROOT / "app" / "templates" / "learning-hub.html").exists()
    assert (ROOT / "app" / "static" / "css" / "learn.css").exists()
    assert (ROOT / "app" / "static" / "js" / "learning-hub.js").exists()
