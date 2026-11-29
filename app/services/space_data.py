from __future__ import annotations

import json
import os
from datetime import date, timedelta
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class SpaceDataService:
    timeout_seconds = 15

    def _fetch_json(self, url: str) -> dict[str, Any]:
        request = Request(
            url,
            headers={"User-Agent": "Sohogi-Space-Intelligence/0.8.0"},
        )
        with urlopen(request, timeout=self.timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))

    def asteroid_close_approaches(
        self,
        start_date: date,
        end_date: date,
    ) -> dict[str, Any]:
        if end_date < start_date:
            raise ValueError("end_date cannot precede start_date.")

        if end_date - start_date > timedelta(days=7):
            raise ValueError("The date interval cannot exceed seven days.")

        api_key = os.getenv("NASA_API_KEY", "DEMO_KEY")
        query = urlencode(
            {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "api_key": api_key,
            }
        )
        payload = self._fetch_json(
            f"https://api.nasa.gov/neo/rest/v1/feed?{query}"
        )

        objects: list[dict[str, Any]] = []

        for approach_date, entries in payload.get(
            "near_earth_objects",
            {},
        ).items():
            for entry in entries:
                approaches = entry.get("close_approach_data", [])
                approach = next(
                    (
                        item
                        for item in approaches
                        if item.get("orbiting_body") == "Earth"
                    ),
                    approaches[0] if approaches else None,
                )
                if not approach:
                    continue

                miss = approach.get("miss_distance", {})
                velocity = approach.get("relative_velocity", {})
                diameter = (
                    entry.get("estimated_diameter", {})
                    .get("meters", {})
                )

                objects.append(
                    {
                        "id": entry.get("id"),
                        "name": entry.get("name"),
                        "approach_date": approach_date,
                        "close_approach_time": approach.get(
                            "close_approach_date_full"
                        ),
                        "potentially_hazardous": entry.get(
                            "is_potentially_hazardous_asteroid"
                        ),
                        "estimated_diameter_meters": {
                            "minimum": diameter.get(
                                "estimated_diameter_min"
                            ),
                            "maximum": diameter.get(
                                "estimated_diameter_max"
                            ),
                        },
                        "miss_distance_km": float(
                            miss.get("kilometers", 0)
                        ),
                        "miss_distance_lunar": float(
                            miss.get("lunar", 0)
                        ),
                        "relative_velocity_km_per_second": float(
                            velocity.get(
                                "kilometers_per_second",
                                0,
                            )
                        ),
                        "nasa_jpl_url": entry.get("nasa_jpl_url"),
                    }
                )

        objects.sort(key=lambda item: item["miss_distance_km"])

        return {
            "source": "NASA JPL NeoWs",
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "count": len(objects),
            "objects": objects,
        }
