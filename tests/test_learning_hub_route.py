from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_learning_service_is_initialized_before_route() -> None:
    main_text = (ROOT / "app" / "main.py").read_text(encoding="utf-8")

    initialization = main_text.index("learning_service = LearningService(")
    route = main_text.index('@app.get("/learning-hub")')

    assert initialization < route


def test_learning_hub_assets_exist() -> None:
    assert (ROOT / "app" / "data" / "learning_topics.json").exists()
    assert (ROOT / "app" / "templates" / "learning-hub.html").exists()
    assert (ROOT / "app" / "static" / "learning-hub.css").exists()
    assert (ROOT / "app" / "static" / "learning-hub.js").exists()
