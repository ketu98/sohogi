"""Health check and the research diagnostics page."""
from __future__ import annotations

import os
import socket
import time
from concurrent.futures import ThreadPoolExecutor, wait
from urllib.request import Request, urlopen

from fastapi import APIRouter

from app import core
from app.config import APP_NAME, APP_VERSION

router = APIRouter(tags=["system"])

DIAGNOSTIC_HOSTS = ["en.wikipedia.org", "html.duckduckgo.com", "lite.duckduckgo.com", "api.duckduckgo.com"]


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy", "application": APP_NAME, "version": APP_VERSION, "architecture": "routers-v12"}


def _tcp(host: str, family: int) -> str:
    started = time.monotonic()
    try:
        info = socket.getaddrinfo(host, 443, family, socket.SOCK_STREAM)
    except Exception as exc:  # noqa: BLE001 - reported, not raised
        return f"no address ({type(exc).__name__})"
    try:
        with socket.socket(family, socket.SOCK_STREAM) as sock:
            sock.settimeout(5)
            sock.connect(info[0][4])
        return f"ok in {time.monotonic() - started:.2f}s"
    except Exception as exc:  # noqa: BLE001
        return f"failed after {time.monotonic() - started:.2f}s ({type(exc).__name__})"


def _https(host: str) -> str:
    started = time.monotonic()
    try:
        request = Request(f"https://{host}/", headers={"User-Agent": "SohogiSpace/12 diagnostics"})
        with urlopen(request, timeout=8) as response:
            return f"HTTP {response.status} in {time.monotonic() - started:.2f}s"
    except Exception as exc:  # noqa: BLE001
        code = getattr(exc, "code", None)
        return f"{f'HTTP {code}' if code else type(exc).__name__} after {time.monotonic() - started:.2f}s"


@router.get("/research-diagnostics")
def research_diagnostics() -> dict:
    """Check, from this server, which of Ask Space's free sources answer. No keys are shown."""
    pool = ThreadPoolExecutor(max_workers=13)
    tasks = {
        ("ask_space", "wikipedia_results"): pool.submit(
            lambda: f"{len(core.research._wikipedia_search('What is a black hole?'))} extract(s)"
        )
    }
    for host in DIAGNOSTIC_HOSTS:
        tasks[(host, "ipv4")] = pool.submit(_tcp, host, socket.AF_INET)
        tasks[(host, "ipv6")] = pool.submit(_tcp, host, socket.AF_INET6)
        tasks[(host, "https")] = pool.submit(_https, host)
    wait(tasks.values(), timeout=15)
    pool.shutdown(wait=False, cancel_futures=True)

    checks: dict = {host: {} for host in DIAGNOSTIC_HOSTS + ["ask_space"]}
    for (host, kind), future in tasks.items():
        checks[host][kind] = future.result() if future.done() else "still waiting after 15s"
    return {
        "commit": os.getenv("RENDER_GIT_COMMIT", "local")[:7],
        "answer_engine": "gemini" if core.research.settings.uses_gemini else "ollama",
        "checks": checks,
    }
