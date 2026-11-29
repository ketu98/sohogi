from __future__ import annotations

import argparse
import json
import ssl
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.services.knowledge import SpaceKnowledgeService  # noqa: E402


def check_url(url: str, timeout: int) -> dict[str, Any]:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; "
            "SohogiSpaceLinkChecker/0.8.7)"
        ),
        "Accept": "text/html,application/xhtml+xml,application/json",
    }

    context = ssl.create_default_context()

    for method in ("HEAD", "GET"):
        request = Request(url, headers=headers, method=method)
        try:
            with urlopen(
                request,
                timeout=timeout,
                context=context,
            ) as response:
                return {
                    "status": "reachable",
                    "http_status": response.status,
                    "final_url": response.geturl(),
                    "redirected": response.geturl() != url,
                    "method": method,
                }
        except HTTPError as exc:
            if exc.code in {401, 403, 405, 429} and method == "HEAD":
                continue
            return {
                "status": (
                    "restricted"
                    if exc.code in {401, 403, 429}
                    else "broken"
                ),
                "http_status": exc.code,
                "final_url": exc.geturl(),
                "redirected": exc.geturl() != url,
                "method": method,
                "error": str(exc),
            }
        except URLError as exc:
            if method == "HEAD":
                continue
            return {
                "status": "unreachable",
                "http_status": None,
                "final_url": url,
                "redirected": False,
                "method": method,
                "error": str(exc.reason),
            }
        except Exception as exc:
            if method == "HEAD":
                continue
            return {
                "status": "error",
                "http_status": None,
                "final_url": url,
                "redirected": False,
                "method": method,
                "error": str(exc),
            }

    return {
        "status": "unreachable",
        "http_status": None,
        "final_url": url,
        "redirected": False,
        "error": "No request method succeeded.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate mission and agency official links."
    )
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--timeout", type=int, default=15)
    args = parser.parse_args()

    service = SpaceKnowledgeService(
        PROJECT_ROOT / "app" / "data" / "space_knowledge.json"
    )

    entries: list[dict[str, Any]] = []

    for mission in service.missions():
        link = mission["official_link"]
        if link["url"]:
            entries.append(
                {
                    "entity_type": "mission",
                    "entity_id": mission["id"],
                    "name": mission["name"],
                    "url": link["url"],
                    "link_kind": link["kind"],
                }
            )

    for agency in service.agencies():
        url = agency.get("official_url", "")
        if url:
            entries.append(
                {
                    "entity_type": "agency",
                    "entity_id": agency["id"],
                    "name": agency["short_name"],
                    "url": url,
                    "link_kind": "agency",
                }
            )

    unique_by_url = {
        entry["url"]: entry
        for entry in entries
    }

    results_by_url: dict[str, dict[str, Any]] = {}

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        future_map = {
            executor.submit(
                check_url,
                url,
                args.timeout,
            ): url
            for url in unique_by_url
        }

        for future in as_completed(future_map):
            url = future_map[future]
            results_by_url[url] = future.result()

    results = []
    for entry in entries:
        result = dict(entry)
        result.update(results_by_url[entry["url"]])
        results.append(result)

    summary: dict[str, int] = {}
    for item in results:
        summary[item["status"]] = (
            summary.get(item["status"], 0) + 1
        )

    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_entries": len(results),
        "unique_urls": len(unique_by_url),
        "summary": summary,
        "results": results,
    }

    output = (
        PROJECT_ROOT
        / "app"
        / "data"
        / "reports"
        / "official-link-health.json"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(json.dumps(report["summary"], indent=2))
    print(f"Report: {output}")

    return 1 if summary.get("broken", 0) else 0


if __name__ == "__main__":
    raise SystemExit(main())
