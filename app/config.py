from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
CACHE_DIR = PROJECT_DIR / "cache"
OUTPUT_DIR = PROJECT_DIR / "output"
STATIC_DIR = BASE_DIR / "static"
TEMPLATE_DIR = BASE_DIR / "templates"

CACHE_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

APP_NAME = "Sohogi Space Intelligence"
APP_VERSION = "12.2.0"
AUTHOR = "Aniket Ghosh"
AUTHOR_URL = "https://aniketghosh98.netlify.app/"
COPYRIGHT_START = 2025
