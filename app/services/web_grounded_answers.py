from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote_plus, urlencode
from urllib.request import Request, urlopen


AUTHORITATIVE_DOMAINS = (
    "nasa.gov",
    "esa.int",
    "isro.gov.in",
    "jaxa.jp",
    "noaa.gov",
    "usgs.gov",
    "nro.gov",
    "nsf.gov",
    "eso.org",
    "stsci.edu",
    "caltech.edu",
    "mit.edu",
    "harvard.edu",
    "cam.ac.uk",
    "ox.ac.uk",
    "arxiv.org",
    "nature.com",
    "science.org",
)


@dataclass(frozen=True)
class WebGroundedSettings:
    gemini_api_key: str
    gemini_model: str
    youtube_api_key: str
    timeout_seconds: int

    @classmethod
    def from_environment(cls) -> "WebGroundedSettings":
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv(
                "SOHOGI_GEMINI_MODEL",
                "gemini-3.6-flash",
            ).strip(),
            youtube_api_key=os.getenv(
                "YOUTUBE_API_KEY",
                "",
            ).strip(),
            timeout_seconds=max(
                10,
                int(
                    os.getenv(
                        "SOHOGI_WEB_TIMEOUT_SECONDS",
                        "75",
                    )
                ),
            ),
        )


class WebGroundedAnswerError(RuntimeError):
    pass


class WebGroundedAnswerService:
    def __init__(
        self,
        *,
        local_question_service: Any,
        settings: WebGroundedSettings | None = None,
    ) -> None:
        self.local_question_service = local_question_service
        self.settings = (
            settings
            if settings is not None
            else WebGroundedSettings.from_environment()
        )

    def status(self) -> dict[str, Any]:
        return {
            "web_grounding_configured": bool(
                self.settings.gemini_api_key
            ),
            "youtube_configured": bool(
                self.settings.youtube_api_key
            ),
            "gemini_model": self.settings.gemini_model,
            "provider": "Gemini API with Google Search grounding",
        }

    def _request_json(
        self,
        *,
        url: str,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        body = (
            json.dumps(payload).encode("utf-8")
            if payload is not None
            else None
        )
        request = Request(
            url,
            data=body,
            method=method,
            headers=headers or {},
        )

        try:
            with urlopen(
                request,
                timeout=self.settings.timeout_seconds,
            ) as response:
                return json.loads(
                    response.read().decode("utf-8")
                )
        except HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8")
            except Exception:
                detail = str(exc)
            raise WebGroundedAnswerError(
                f"Web-grounding provider returned HTTP {exc.code}: "
                f"{detail[:500]}"
            ) from exc
        except URLError as exc:
            raise WebGroundedAnswerError(
                "Could not reach the web-grounding provider. "
                "Check the internet connection and API configuration."
            ) from exc
        except json.JSONDecodeError as exc:
            raise WebGroundedAnswerError(
                "The web-grounding provider returned invalid JSON."
            ) from exc

    def _build_prompt(
        self,
        question: str,
        local_matches: list[dict[str, Any]],
    ) -> str:
        local_context = "\n".join(
            (
                f"- {item['title']} "
                f"({item['entity_type']})"
            )
            for item in local_matches[:5]
        ) or "- No close local Sohogi record."

        return f"""
You are the live, source-grounded research engine for the Sohogi Space
Intelligence Platform.

USER QUESTION:
{question}

TASK:
1. Search the live web before answering.
2. Prefer primary and authoritative sources:
   NASA, ESA, ISRO, JAXA, NOAA, recognized observatories,
   universities, peer-reviewed papers and official mission pages.
3. Consult multiple independent sources when the question is factual,
   comparative, current, uncertain or hypothetical.
4. Aim to examine up to ten useful search results, but prioritize source
   quality over merely reaching a number.
5. Answer the exact relationship and intent in the question. Do not replace
   it with a general definition of a related term.
6. For a hypothetical question, clearly state assumptions before describing
   consequences.
7. If reliable sources disagree, explain the disagreement.
8. If evidence is insufficient, say so directly instead of guessing.
9. Do not fabricate URLs, dates, measurements, missions or quotations.
10. Write for an interested general reader first, followed by a concise
    technical explanation.
11. Do not include a separate bibliography in the prose. The application will
    display grounding sources from API metadata.

OUTPUT FORMAT:
Direct answer:
<2-5 clear sentences>

Why:
<concise explanation>

Important nuance:
<uncertainty, assumptions, disagreement, or "None">

Confidence:
<High, Medium, or Low> — <one sentence reason>

RELATED LOCAL SOHOGI RECORDS:
{local_context}
""".strip()

    def _extract_text(
        self,
        response: dict[str, Any],
    ) -> str:
        candidates = response.get("candidates") or []
        if not candidates:
            return ""

        parts = (
            candidates[0]
            .get("content", {})
            .get("parts", [])
        )
        return "\n".join(
            str(part.get("text", ""))
            for part in parts
            if part.get("text")
        ).strip()

    def _grounding_metadata(
        self,
        response: dict[str, Any],
    ) -> dict[str, Any]:
        candidates = response.get("candidates") or []
        if not candidates:
            return {}
        return candidates[0].get(
            "groundingMetadata",
            {},
        ) or {}

    def _sources(
        self,
        metadata: dict[str, Any],
    ) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        seen: set[str] = set()

        for index, chunk in enumerate(
            metadata.get("groundingChunks", [])
        ):
            web = chunk.get("web") or {}
            uri = str(web.get("uri", "")).strip()
            title = str(web.get("title", "")).strip()

            if not uri or uri in seen:
                continue

            seen.add(uri)
            normalized = f"{title} {uri}".lower()
            authoritative = any(
                domain in normalized
                for domain in AUTHORITATIVE_DOMAINS
            )

            result.append(
                {
                    "index": index + 1,
                    "title": title or f"Web source {index + 1}",
                    "url": uri,
                    "authoritative": authoritative,
                    "source_type": (
                        "Authoritative / primary"
                        if authoritative
                        else "Web source"
                    ),
                }
            )

            if len(result) == 10:
                break

        return sorted(
            result,
            key=lambda item: (
                not item["authoritative"],
                item["index"],
            ),
        )

    def _supports(
        self,
        metadata: dict[str, Any],
    ) -> list[dict[str, Any]]:
        supports = []

        for support in metadata.get(
            "groundingSupports",
            [],
        ):
            segment = support.get("segment") or {}
            text = str(segment.get("text", "")).strip()
            indices = [
                int(index) + 1
                for index in support.get(
                    "groundingChunkIndices",
                    [],
                )
                if isinstance(index, int)
            ]

            if text and indices:
                supports.append(
                    {
                        "text": text,
                        "source_indices": indices,
                    }
                )

        return supports[:30]

    def _youtube_results(
        self,
        question: str,
    ) -> list[dict[str, str]]:
        if not self.settings.youtube_api_key:
            encoded = quote_plus(
                f"{question} NASA ESA ISRO JAXA"
            )
            return [
                {
                    "title": "Search official space videos",
                    "channel": "YouTube search",
                    "description": (
                        "Search results focused on major official "
                        "space-agency channels."
                    ),
                    "thumbnail": "",
                    "url": (
                        "https://www.youtube.com/results"
                        f"?search_query={encoded}"
                    ),
                }
            ]

        params = urlencode(
            {
                "part": "snippet",
                "q": (
                    f"{question} "
                    "NASA OR ESA OR ISRO OR JAXA"
                ),
                "type": "video",
                "maxResults": 6,
                "order": "relevance",
                "safeSearch": "strict",
                "videoEmbeddable": "true",
                "key": self.settings.youtube_api_key,
            }
        )
        payload = self._request_json(
            url=(
                "https://www.googleapis.com/"
                f"youtube/v3/search?{params}"
            )
        )

        videos = []
        for item in payload.get("items", []):
            video_id = (
                item.get("id", {})
                .get("videoId", "")
            )
            snippet = item.get("snippet", {})
            if not video_id:
                continue

            thumbnails = snippet.get(
                "thumbnails",
                {},
            )
            thumbnail = (
                thumbnails.get("medium", {})
                .get("url")
                or thumbnails.get("default", {})
                .get("url", "")
            )

            videos.append(
                {
                    "title": snippet.get(
                        "title",
                        "YouTube video",
                    ),
                    "channel": snippet.get(
                        "channelTitle",
                        "",
                    ),
                    "description": snippet.get(
                        "description",
                        "",
                    ),
                    "thumbnail": thumbnail,
                    "url": (
                        "https://www.youtube.com/"
                        f"watch?v={video_id}"
                    ),
                }
            )

        return videos

    def _local_resources(
        self,
        question: str,
    ) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
        matches = self.local_question_service.search(
            question,
            limit=7,
        )

        resources: list[dict[str, str]] = []
        seen: set[str] = set()

        for match in matches:
            route = str(match.get("route", "")).strip()
            if not route or route in seen:
                continue
            seen.add(route)
            resources.append(
                {
                    "title": match["title"],
                    "description": (
                        match["entity_type"].title()
                    ),
                    "url": route,
                }
            )

        return matches, resources

    def answer(
        self,
        question: str,
        *,
        search_web: bool = True,
        include_videos: bool = True,
    ) -> dict[str, Any]:
        clean_question = question.strip()
        if len(clean_question) < 3:
            raise ValueError(
                "Please enter a more complete space-related question."
            )

        local_matches, local_resources = (
            self._local_resources(clean_question)
        )

        if not search_web:
            local = self.local_question_service.answer(
                clean_question,
                use_ai=False,
            )
            local["web_grounding_used"] = False
            local["search_queries"] = []
            local["grounding_sources"] = []
            local["citation_supports"] = []
            local["videos"] = (
                self._youtube_results(clean_question)
                if include_videos
                else []
            )
            return local

        if not self.settings.gemini_api_key:
            return {
                "question": clean_question,
                "answer": (
                    "Live Google Search grounding is not configured on this "
                    "Sohogi instance. Add GEMINI_API_KEY and restart the API. "
                    "The system has intentionally not generated an ungrounded "
                    "answer."
                ),
                "answer_mode": "web grounding not configured",
                "confidence": "low",
                "confidence_note": (
                    "No live search was performed, so Sohogi refused to guess."
                ),
                "web_grounding_used": False,
                "search_queries": [],
                "grounding_sources": [],
                "citation_supports": [],
                "resources": {
                    "sohogi": local_resources,
                    "official": [],
                    "research": [
                        {
                            "title": "Search Google Scholar",
                            "description": "Academic papers and citations",
                            "url": (
                                "https://scholar.google.com/scholar"
                                f"?q={quote_plus(clean_question)}"
                            ),
                        }
                    ],
                    "videos": [],
                },
                "videos": (
                    self._youtube_results(clean_question)
                    if include_videos
                    else []
                ),
                "matched_records": [],
                "disclaimer": (
                    "Configure GEMINI_API_KEY to enable current, cited answers."
                ),
            }

        endpoint = (
            "https://generativelanguage.googleapis.com/"
            f"v1beta/models/{self.settings.gemini_model}:generateContent"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": self._build_prompt(
                                clean_question,
                                local_matches,
                            )
                        }
                    ]
                }
            ],
            "tools": [
                {
                    "google_search": {}
                }
            ],
            "generationConfig": {
                "temperature": 0.15,
                "maxOutputTokens": 1800,
            },
        }
        response = self._request_json(
            url=endpoint,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": (
                    self.settings.gemini_api_key
                ),
            },
            payload=payload,
        )

        answer_text = self._extract_text(response)
        metadata = self._grounding_metadata(response)
        sources = self._sources(metadata)
        supports = self._supports(metadata)
        search_queries = [
            str(query)
            for query in metadata.get(
                "webSearchQueries",
                [],
            )
            if query
        ]

        if not answer_text:
            raise WebGroundedAnswerError(
                "The provider returned no answer text."
            )

        if not sources:
            confidence = "low"
            confidence_note = (
                "The model returned text without grounding sources. "
                "Treat the response as unverified."
            )
        else:
            authoritative_count = sum(
                source["authoritative"]
                for source in sources
            )
            confidence = (
                "high"
                if authoritative_count >= 2
                else "medium"
            )
            confidence_note = (
                f"Grounded in {len(sources)} web source(s), including "
                f"{authoritative_count} recognized authoritative source(s)."
            )

        official_resources = [
            {
                "title": source["title"],
                "description": source["source_type"],
                "url": source["url"],
            }
            for source in sources
            if source["authoritative"]
        ]
        research_resources = [
            {
                "title": source["title"],
                "description": source["source_type"],
                "url": source["url"],
            }
            for source in sources
            if not source["authoritative"]
        ]

        videos = (
            self._youtube_results(clean_question)
            if include_videos
            else []
        )

        return {
            "question": clean_question,
            "answer": answer_text,
            "answer_mode": (
                "Gemini + live Google Search grounding"
            ),
            "confidence": confidence,
            "confidence_note": confidence_note,
            "web_grounding_used": True,
            "search_queries": search_queries,
            "grounding_sources": sources,
            "citation_supports": supports,
            "resources": {
                "sohogi": local_resources,
                "official": official_resources,
                "research": research_resources,
                "videos": [],
            },
            "videos": videos,
            "matched_records": [
                {
                    "id": match["id"],
                    "title": match["title"],
                    "entity_type": match["entity_type"],
                    "score": match["score"],
                    "route": match["route"],
                }
                for match in local_matches
            ],
            "disclaimer": (
                "This answer was generated from live search evidence. "
                "Open the cited sources for critical scientific, technical, "
                "medical, legal, safety or mission-planning decisions."
            ),
        }
