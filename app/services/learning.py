from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class LearningService:
    def __init__(self, data_path: Path) -> None:
        self.data_path = data_path
        self._topics = json.loads(data_path.read_text(encoding="utf-8"))

    def topics(
        self,
        category: str | None = None,
        audience: str | None = None,
        query: str | None = None,
    ) -> list[dict[str, Any]]:
        normalized_query = (query or "").strip().lower()
        results = []

        for topic in self._topics:
            if category and topic["category"] != category:
                continue
            if audience and topic["audience"] != audience:
                continue

            if normalized_query:
                haystack = " ".join(
                    [
                        topic["title"],
                        topic["summary"],
                        topic["analogy"],
                        topic["real_example"],
                        topic["category"],
                    ]
                ).lower()
                if normalized_query not in haystack:
                    continue

            results.append(dict(topic))

        return results

    def topic(self, topic_id: str) -> dict[str, Any] | None:
        return next(
            (
                dict(topic)
                for topic in self._topics
                if topic["id"] == topic_id
            ),
            None,
        )

    def categories(self) -> list[str]:
        return sorted({topic["category"] for topic in self._topics})

    def statistics(self) -> dict[str, int]:
        return {
            "topic_count": len(self._topics),
            "category_count": len(self.categories()),
            "beginner_count": sum(
                topic["audience"] == "Beginner"
                for topic in self._topics
            ),
            "explorer_count": sum(
                topic["audience"] == "Explorer"
                for topic in self._topics
            ),
        }
