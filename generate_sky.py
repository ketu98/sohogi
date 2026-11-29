from __future__ import annotations

import argparse
from datetime import datetime

from app.sky_engine import generate_sky_chart


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a labelled sky chart."
    )
    parser.add_argument("--latitude", type=float, required=True)
    parser.add_argument("--longitude", type=float, required=True)
    parser.add_argument(
        "--datetime",
        required=True,
        help="ISO datetime with timezone, e.g. 2026-08-02T21:00:00+05:30",
    )
    parser.add_argument("--minimum-altitude", type=float, default=0)
    return parser.parse_args()


def main() -> None:
    args = parse_arguments()
    observation_datetime = datetime.fromisoformat(args.datetime)

    objects, utc_datetime, output_path = generate_sky_chart(
        latitude=args.latitude,
        longitude=args.longitude,
        observation_datetime=observation_datetime,
        minimum_altitude=args.minimum_altitude,
    )

    print(f"Observation time (UTC): {utc_datetime.isoformat()}")
    print(f"Image created: {output_path}")
    print("\nVisible objects:")

    for item in objects:
        print(
            f"- {item['name']}: "
            f"altitude={item['altitude_degrees']}°, "
            f"azimuth={item['azimuth_degrees']}°"
        )


if __name__ == "__main__":
    main()
