"""Pictures for missions, rockets, engines, spacecraft, organizations and agencies.

Images come from the lead image of each subject's Wikipedia article, which Wikipedia
only returns for freely licensed files on Wikimedia Commons. Every picture links back
to its Commons file page, where the author and licence are listed.

Lookups happen in a background thread at start-up and on demand, and results are kept
in memory and in cache/media.json so a restart doesn't repeat them.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

log = logging.getLogger("sohogi.media")

API = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "SohogiSpace/12 (https://sohogi.onrender.com; educational space website) python-urllib"
KINDS = ("mission", "rocket", "engine", "spacecraft", "organization", "agency")
SEARCH_HINT = {
    "mission": "space mission",
    "rocket": "launch vehicle rocket",
    "engine": "rocket engine",
    "spacecraft": "spacecraft",
    "organization": "space",
    "agency": "space agency",
}
MISS_RETRY_SECONDS = 6 * 3600

# Article titles for subjects whose Sohogi name isn't the Wikipedia title.
TITLES: dict[tuple[str, str], str] = {
    ("mission", "jwst"): "James Webb Space Telescope",
    ("mission", "hubble"): "Hubble Space Telescope",
    ("mission", "mangalyaan"): "Mars Orbiter Mission",
    ("mission", "artemis-1"): "Artemis I",
    ("mission", "cassini-huygens"): "Cassini–Huygens",
    ("mission", "perseverance"): "Perseverance (rover)",
    ("rocket", "saturn-v"): "Saturn V",
    ("rocket", "atlas-v"): "Atlas V",
    ("rocket", "atlas-legacy"): "Atlas (rocket family)",
    ("rocket", "delta-ii"): "Delta II",
    ("rocket", "delta-iv-heavy"): "Delta IV Heavy",
    ("rocket", "titan-iiie"): "Titan IIIE",
    ("rocket", "titan-ivb"): "Titan IV",
    ("rocket", "r-7"): "R-7 (rocket family)",
    ("rocket", "soyuz"): "Soyuz (rocket family)",
    ("rocket", "proton"): "Proton (rocket family)",
    ("rocket", "long-march-5"): "Long March 5",
    ("rocket", "long-march-3b"): "Long March 3B",
    ("rocket", "space-shuttle"): "Space Shuttle",
    ("rocket", "m-v"): "M-V",
    ("rocket", "ariane-1"): "Ariane 1",
    ("rocket", "ariane-5"): "Ariane 5",
    ("rocket", "ariane-6"): "Ariane 6",
    ("rocket", "vega-c"): "Vega C",
    ("rocket", "pslv"): "Polar Satellite Launch Vehicle",
    ("rocket", "gslv-mk-ii"): "Geosynchronous Satellite Launch Vehicle",
    ("rocket", "lvm3"): "LVM3",
    ("rocket", "sslv"): "Small Satellite Launch Vehicle",
    ("rocket", "slv-3"): "Satellite Launch Vehicle",
    ("rocket", "sls-block-1"): "Space Launch System",
    ("rocket", "falcon-9"): "Falcon 9",
    ("rocket", "falcon-heavy"): "Falcon Heavy",
    ("rocket", "starship"): "SpaceX Starship",
    ("rocket", "h-iia"): "H-IIA",
    ("rocket", "h3"): "H3 (rocket)",
    ("engine", "f-1"): "Rocketdyne F-1",
    ("engine", "j-2"): "Rocketdyne J-2",
    ("engine", "rl10"): "RL10",
    ("engine", "rs-25"): "RS-25",
    ("engine", "rs-68a"): "RS-68",
    ("engine", "rs-27a"): "RS-27A",
    ("engine", "rd-180"): "RD-180",
    ("engine", "rd-107"): "RD-107",
    ("engine", "rd-108"): "RD-108",
    ("engine", "rd-275"): "RD-275",
    ("engine", "lr87"): "LR87",
    ("engine", "vikas"): "Vikas (rocket engine)",
    ("engine", "ce-20"): "CE-20",
    ("engine", "ce-7-5"): "CE-7.5",
    ("engine", "merlin-1d"): "SpaceX Merlin",
    ("engine", "merlin-vacuum"): "SpaceX Merlin",
    ("engine", "raptor"): "SpaceX Raptor",
    ("engine", "raptor-vacuum"): "SpaceX Raptor",
    ("engine", "vulcain-2"): "Vulcain (rocket engine)",
    ("engine", "vulcain-2-1"): "Vulcain (rocket engine)",
    ("engine", "hm7b"): "HM7B",
    ("engine", "vinci"): "Vinci (rocket engine)",
    ("engine", "le-7a"): "LE-7",
    ("engine", "le-9"): "LE-9",
    ("engine", "le-5b"): "LE-5",
    ("engine", "le-5b-3"): "LE-5",
    ("engine", "yf-100"): "YF-100",
    ("engine", "yf-77"): "YF-77",
    ("engine", "p120c"): "P120",
    ("engine", "s200-solid-motor"): "S200 (rocket booster)",
    ("engine", "sls-solid-booster"): "Space Launch System Solid Rocket Booster",
    ("organization", "spacex"): "SpaceX",
    ("organization", "aerojet-rocketdyne"): "Aerojet Rocketdyne",
}

_STOP = {"the", "of", "and", "for", "space", "mission", "rocket", "engine", "a", "an", "to", "in", "on", "with", "centre", "center"}


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP}


def _plausible(name: str, title: str) -> bool:
    """A search result must share a distinctive word with the subject's name."""
    want, got = _tokens(name), _tokens(title)
    return bool(want & got)


class MediaService:
    def __init__(self, cache_path: Path, fetch_json: Callable[[str], dict] | None = None, timeout: float = 8.0) -> None:
        self.cache_path = cache_path
        self.timeout = timeout
        self._fetch = fetch_json or self._http_json
        self._lock = threading.Lock()
        self._key_locks: dict[str, threading.Lock] = {}
        self._cache: dict[str, dict[str, Any]] = {}
        self._names: dict[str, str] = {}
        try:
            self._cache = json.loads(cache_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._cache = {}

    # ------------------------------------------------------------ registration
    def register(self, kind: str, entity_id: str, name: str, wikipedia: str | None = None) -> None:
        key = f"{kind}/{entity_id}"
        self._names[key] = name
        if wikipedia:
            TITLES[(kind, entity_id)] = wikipedia

    def known(self, kind: str, entity_id: str) -> bool:
        return f"{kind}/{entity_id}" in self._names

    # ------------------------------------------------------------ lookups
    def _http_json(self, url: str) -> dict:
        request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        with urlopen(request, timeout=self.timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def _query(self, **params: Any) -> dict:
        base = {"action": "query", "format": "json", "formatversion": "2", "redirects": "1",
                "prop": "pageimages|pageprops", "piprop": "thumbnail|name", "pithumbsize": "800", "ppprop": "disambiguation"}
        base.update(params)
        return self._fetch(f"{API}?{urlencode(base)}")

    @staticmethod
    def _record(page: dict) -> dict[str, Any] | None:
        if page.get("missing") or "disambiguation" in (page.get("pageprops") or {}):
            return None
        thumb = (page.get("thumbnail") or {}).get("source")
        if not thumb:
            return None
        title = page["title"]
        file_name = page.get("pageimage") or ""
        return {
            "image": thumb,
            "width": (page.get("thumbnail") or {}).get("width"),
            "height": (page.get("thumbnail") or {}).get("height"),
            "article": title,
            "article_url": f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
            "file": file_name,
            "credit_url": f"https://commons.wikimedia.org/wiki/File:{quote(file_name)}" if file_name
            else f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
            "fetched": int(time.time()),
        }

    def _by_titles(self, titles: list[str]) -> dict[str, dict[str, Any] | None]:
        """Look up to 50 article titles in one request. Returns requested title -> record."""
        data = self._query(titles="|".join(titles))
        q = data.get("query", {})
        alias: dict[str, str] = {t: t for t in titles}
        for step in q.get("normalized", []) + q.get("redirects", []):
            for original, current in list(alias.items()):
                if current == step["from"]:
                    alias[original] = step["to"]
        pages = {p["title"]: p for p in q.get("pages", [])}
        return {t: (self._record(pages[alias[t]]) if alias[t] in pages else None) for t in titles}

    def _by_search(self, kind: str, name: str) -> dict[str, Any] | None:
        data = self._query(generator="search", gsrsearch=f"{name} {SEARCH_HINT.get(kind, '')}".strip(), gsrlimit="3")
        pages = sorted(data.get("query", {}).get("pages", []), key=lambda p: p.get("index", 99))
        for page in pages:
            if _plausible(name, page.get("title", "")):
                record = self._record(page)
                if record:
                    return record
        return None

    def _store(self, key: str, record: dict[str, Any] | None) -> None:
        with self._lock:
            self._cache[key] = record or {"miss": True, "fetched": int(time.time())}

    def _fresh(self, key: str) -> bool:
        entry = self._cache.get(key)
        if not entry:
            return False
        return not entry.get("miss") or time.time() - entry.get("fetched", 0) < MISS_RETRY_SECONDS

    def lookup(self, kind: str, entity_id: str) -> dict[str, Any] | None:
        """Image record for one subject, fetching it if it isn't cached yet."""
        key = f"{kind}/{entity_id}"
        if self._fresh(key):
            entry = self._cache[key]
            return None if entry.get("miss") else entry
        name = self._names.get(key)
        if not name:
            return None
        with self._lock:
            key_lock = self._key_locks.setdefault(key, threading.Lock())
        with key_lock:
            if self._fresh(key):
                entry = self._cache[key]
                return None if entry.get("miss") else entry
            record = None
            try:
                title = TITLES.get((kind, entity_id), name)
                record = self._by_titles([title]).get(title)
                if not record:
                    record = self._by_search(kind, name)
            except Exception as error:  # network trouble: try again later, don't cache a miss
                log.warning("media lookup failed for %s: %s", key, error)
                return None
            self._store(key, record)
            self._save_soon()
            return record

    # ------------------------------------------------------------ warm-up
    def warm(self, workers: int = 4) -> None:
        """Fetch every registered subject: batched title lookups first, then searches for the rest."""
        pending = [k for k in self._names if not self._fresh(k)]
        if not pending:
            return
        log.info("media warm-up: %d subjects", len(pending))
        titles = {k: TITLES.get(tuple(k.split("/", 1)), self._names[k]) for k in pending}
        unresolved = []
        keys = list(pending)
        for start in range(0, len(keys), 45):
            chunk = keys[start:start + 45]
            try:
                found = self._by_titles(sorted({titles[k] for k in chunk}))
            except Exception as error:
                log.warning("media batch failed: %s", error)
                return
            for key in chunk:
                record = found.get(titles[key])
                if record:
                    self._store(key, record)
                else:
                    unresolved.append(key)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(lambda k: self.lookup(*k.split("/", 1)), unresolved))
        self.save()
        log.info("media warm-up done: %d with images", sum(1 for v in self._cache.values() if not v.get("miss")))

    def warm_in_background(self) -> None:
        threading.Thread(target=self.warm, name="media-warm", daemon=True).start()

    # ------------------------------------------------------------ persistence
    _save_timer: threading.Timer | None = None

    def _save_soon(self) -> None:
        if self._save_timer is None:
            self._save_timer = threading.Timer(5.0, self.save)
            self._save_timer.daemon = True
            self._save_timer.start()

    def save(self) -> None:
        self._save_timer = None
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            with self._lock:
                text = json.dumps(self._cache, ensure_ascii=False)
            self.cache_path.write_text(text, encoding="utf-8")
        except OSError as error:
            log.warning("could not save media cache: %s", error)

    def stats(self) -> dict[str, int]:
        hits = sum(1 for v in self._cache.values() if not v.get("miss"))
        return {"registered": len(self._names), "cached": len(self._cache), "with_image": hits}
