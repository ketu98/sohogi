from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.ingestion.pipeline import KnowledgeSyncPipeline  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch, normalize, validate, deduplicate, and optionally apply "
            "space-mission catalogue updates."
        )
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help=(
            "Write validated merged records into app/data/missions. "
            "Without this flag the command performs a dry run."
        ),
    )
    parser.add_argument(
        "--source",
        action="append",
        default=[],
        help=(
            "Limit the run to one or more source IDs. "
            "Repeat this option for multiple sources."
        ),
    )
    parser.add_argument(
        "--strict-network",
        action="store_true",
        help="Treat live-feed connection failures as blocking errors.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    pipeline = KnowledgeSyncPipeline(PROJECT_ROOT)

    result = pipeline.run(
        apply=args.apply,
        selected_source_ids=set(args.source) or None,
        allow_network_failure=not args.strict_network,
    )

    print(json.dumps(result.as_dict(), indent=2))

    return 1 if result.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
