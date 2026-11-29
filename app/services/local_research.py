from __future__ import annotations

import html
import logging
import ipaddress
import json
import socket
import os
import re
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote_plus, unquote, urlencode, urlparse
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup


AUTHORITATIVE_DOMAINS = (
    "nasa.gov",
    "esa.int",
    "isro.gov.in",
    "jaxa.jp",
    "noaa.gov",
    "usgs.gov",
    "nsf.gov",
    "eso.org",
    "stsci.edu",
    "spacetelescope.org",
    "caltech.edu",
    "mit.edu",
    "harvard.edu",
    "cam.ac.uk",
    "ox.ac.uk",
    "arxiv.org",
    "nature.com",
    "science.org",
)

LOW_QUALITY_DOMAINS = (
    "pinterest.",
    "quora.",
    "facebook.",
    "instagram.",
    "tiktok.",
)

LOG = logging.getLogger("sohogi.research")

# Some hosts (e.g. Render) can't reach DuckDuckGo at all. After a failed connection,
# skip DuckDuckGo for a while instead of waiting on it for every question.
_DDG_RETRY_AFTER_SECONDS = 600
_ddg_unreachable_until = 0.0


def _ddg_available() -> bool:
    import time
    return time.monotonic() >= _ddg_unreachable_until


def _mark_ddg_unreachable() -> None:
    import time
    global _ddg_unreachable_until
    _ddg_unreachable_until = time.monotonic() + _DDG_RETRY_AFTER_SECONDS

# Wikimedia asks automated clients for an honest, descriptive User-Agent; browser-looking
# agents from cloud servers get refused.
WIKIMEDIA_USER_AGENT = (
    "SohogiSpace/11.5 (https://github.com/ketu98/sohogi; space-learning research) "
    "Python-urllib"
)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 Chrome/137 Safari/537.36 "
    "SohogiSpaceResearch/11.1"
)


@dataclass(frozen=True)
class LocalResearchSettings:
    ollama_url: str
    ollama_model: str
    search_results: int
    pages_to_read: int
    page_character_limit: int
    timeout_seconds: int
    # When a Gemini API key is set, answers come from Google's Gemini API instead of a local Ollama.
    gemini_api_key: str = ""
    # Limit for each web request (search, page read, Wikipedia). Cloud servers often get slow
    # replies from search engines, so this stays short; the model call keeps timeout_seconds.
    web_timeout_seconds: int = 12
    gemini_model: str = "gemini-flash-latest"

    @property
    def uses_gemini(self) -> bool:
        return bool(self.gemini_api_key)

    @classmethod
    def from_environment(cls) -> "LocalResearchSettings":
        return cls(
            ollama_url=os.getenv(
                "SOHOGI_OLLAMA_URL",
                "http://127.0.0.1:11434",
            ).rstrip("/"),
            ollama_model=os.getenv(
                "SOHOGI_OLLAMA_MODEL",
                "qwen3:4b",
            ).strip(),
            search_results=min(
                10,
                max(
                    5,
                    int(os.getenv("SOHOGI_SEARCH_RESULTS", "10")),
                ),
            ),
            pages_to_read=min(
                8,
                max(
                    3,
                    int(os.getenv("SOHOGI_PAGES_TO_READ", "6")),
                ),
            ),
            page_character_limit=max(
                2500,
                int(
                    os.getenv(
                        "SOHOGI_PAGE_CHARACTER_LIMIT",
                        "7000",
                    )
                ),
            ),
            timeout_seconds=max(
                10,
                int(
                    os.getenv(
                        "SOHOGI_RESEARCH_TIMEOUT_SECONDS",
                        "300",
                    )
                ),
            ),
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            web_timeout_seconds=max(
                3,
                int(os.getenv("SOHOGI_WEB_TIMEOUT_SECONDS", "12")),
            ),
            gemini_model=os.getenv(
                "SOHOGI_GEMINI_MODEL",
                "gemini-flash-latest",
            ).strip(),
        )


class LocalResearchError(RuntimeError):
    pass


class LocalResearchService:
    def __init__(
        self,
        *,
        local_question_service: Any,
        settings: LocalResearchSettings | None = None,
    ) -> None:
        self.local_question_service = local_question_service
        self.settings = (
            settings
            if settings is not None
            else LocalResearchSettings.from_environment()
        )

    def _json_request(
        self,
        *,
        url: str,
        payload: dict[str, Any] | None = None,
        method: str = "GET",
    ) -> dict[str, Any]:
        request = Request(
            url,
            data=(
                json.dumps(payload).encode("utf-8")
                if payload is not None
                else None
            ),
            method=method,
            headers={
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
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
            detail = exc.read().decode(
                "utf-8",
                errors="replace",
            )
            raise LocalResearchError(
                f"Ollama returned HTTP {exc.code}: {detail[:350]}"
            ) from exc
        except URLError as exc:
            raise LocalResearchError(
                "Ollama is not reachable. Start Ollama and ensure its "
                f"API is available at {self.settings.ollama_url}."
            ) from exc
        except json.JSONDecodeError as exc:
            raise LocalResearchError(
                "Ollama returned invalid JSON."
            ) from exc

    def _ollama_tags(self) -> list[str]:
        payload = self._json_request(
            url=f"{self.settings.ollama_url}/api/tags"
        )
        return [
            str(item.get("name", ""))
            for item in payload.get("models", [])
            if item.get("name")
        ]

    def status(self) -> dict[str, Any]:
        if self.settings.uses_gemini:
            return {
                "web_grounding_configured": True,
                "search_provider": "DuckDuckGo HTML search",
                "ollama_ready": True,
                "model_ready": True,
                "ollama_model": self.settings.gemini_model,
                "installed_models": [self.settings.gemini_model],
                "provider": "Free Search + Gemini",
                "error": "",
            }
        try:
            models = self._ollama_tags()
            ollama_ready = True
            model_ready = any(
                name == self.settings.ollama_model
                or name.startswith(
                    f"{self.settings.ollama_model}:"
                )
                for name in models
            )
            error = ""
        except LocalResearchError as exc:
            models = []
            ollama_ready = False
            model_ready = False
            error = str(exc)

        return {
            "web_grounding_configured": True,
            "search_provider": "DuckDuckGo HTML search",
            "ollama_ready": ollama_ready,
            "model_ready": model_ready,
            "ollama_model": self.settings.ollama_model,
            "installed_models": models,
            "provider": "Free Search + Local Ollama",
            "error": error,
        }

    def _domain(self, url: str) -> str:
        return urlparse(url).netloc.lower().removeprefix("www.")

    def _is_authoritative(self, url: str) -> bool:
        domain = self._domain(url)
        return any(
            domain == trusted
            or domain.endswith(f".{trusted}")
            for trusted in AUTHORITATIVE_DOMAINS
        )


    def _normalized_question(self, question: str) -> str:
        value = question.lower()
        replacements = {
            "colour": "color",
            "colours": "colors",
            "blackhole": "black hole",
            "spacecrafts": "spacecraft",
        }
        for source, target in replacements.items():
            value = value.replace(source, target)

        return " ".join(
            re.findall(r"[a-z0-9]+", value)
        )

    def _focus_terms(self, question: str) -> set[str]:
        normalized = self._normalized_question(question)
        stopwords = {
            "what", "which", "who", "when", "where", "why", "how",
            "is", "are", "was", "were", "will", "would", "can",
            "could", "does", "do", "did", "the", "a", "an", "our",
            "your", "their", "its", "in", "on", "at", "to", "from",
            "of", "for", "and", "or", "but", "with", "without",
            "space", "please", "tell", "explain",
        }
        return {
            token
            for token in normalized.split()
            if len(token) > 2 and token not in stopwords
        }

    def _primary_subject(self, question: str) -> str:
        normalized = f" {self._normalized_question(question)} "
        subjects = [
            "black hole",
            "neutron star",
            "solar flare",
            "space weather",
            "rocket engine",
            "gravity assist",
            "staged combustion",
            "milky way",
            "international space station",
            "sun",
            "moon",
            "earth",
            "mars",
            "venus",
            "mercury",
            "jupiter",
            "saturn",
            "uranus",
            "neptune",
            "pluto",
            "asteroid",
            "comet",
            "meteor",
            "star",
            "galaxy",
            "rocket",
            "spacecraft",
            "satellite",
            "orbit",
        ]
        return next(
            (
                subject
                for subject in subjects
                if f" {subject} " in normalized
            ),
            "",
        )

    def _intent_terms(self, question: str) -> set[str]:
        normalized = self._normalized_question(question)
        intents = {
            "color": {"color", "white", "yellow", "red", "blue"},
            "distance": {"distance", "nearest", "closest", "far"},
            "comparison": {"difference", "versus", "compare"},
            "future": {"future", "become", "happen", "change"},
            "mechanism": {"work", "works", "working", "produce"},
            "cause": {"why", "cause", "causes"},
        }
        return {
            label
            for label, terms in intents.items()
            if any(term in normalized.split() for term in terms)
        }

    def _search_queries(self, question: str) -> list[str]:
        normalized = self._normalized_question(question)
        subject = self._primary_subject(question)
        focus = sorted(self._focus_terms(question))

        queries = [normalized]
        if subject:
            queries.append(
                f'"{subject}" {" ".join(focus)} astronomy science'
            )
            queries.append(
                f'"{subject}" {" ".join(focus)} '
                "site:nasa.gov OR site:esa.int OR site:isro.gov.in "
                "OR site:jaxa.jp"
            )
        else:
            queries.append(
                f'{normalized} astronomy science '
                "site:nasa.gov OR site:esa.int OR site:isro.gov.in "
                "OR site:jaxa.jp"
            )

        result = []
        seen = set()
        for query in queries:
            compact = " ".join(query.split())
            if compact and compact not in seen:
                seen.add(compact)
                result.append(compact)
        return result

    def _source_relevance(
        self,
        item: dict[str, Any],
        question: str,
    ) -> float:
        title = str(item.get("title", "")).lower()
        snippet = str(item.get("snippet", "")).lower()
        content = str(item.get("content", "")).lower()
        searchable = self._normalized_question(
            f"{title} {snippet} {content[:2500]}"
        )

        focus = self._focus_terms(question)
        subject = self._primary_subject(question)
        score = 0.0

        if subject:
            subject_tokens = set(subject.split())
            searchable_tokens = set(searchable.split())
            if not subject_tokens.issubset(searchable_tokens):
                return -100.0
            score += 30.0

        matched = {
            term for term in focus if term in searchable.split()
        }
        score += len(matched) * 6.0

        intents = self._intent_terms(question)
        if "color" in intents and any(
            term in searchable.split()
            for term in {"color", "white", "yellow", "spectrum", "wavelength"}
        ):
            score += 12.0

        if not subject and focus and len(matched) < min(2, len(focus)):
            return -50.0

        return score

    def _is_relevant_source(
        self,
        item: dict[str, Any],
        question: str,
    ) -> bool:
        return self._source_relevance(item, question) >= 12.0

    def _quality_score(
        self,
        item: dict[str, Any],
        question: str,
    ) -> float:
        url = str(item.get("url", ""))
        title = str(item.get("title", ""))
        body = str(item.get("snippet", ""))
        domain = self._domain(url)
        normalized = f"{title} {body}".lower()

        if any(bad in domain for bad in LOW_QUALITY_DOMAINS):
            return -100.0

        score = self._source_relevance(item, question)
        if score < 0:
            return score

        if self._is_authoritative(url):
            score += 40.0

        if domain.endswith(".edu"):
            score += 22.0
        elif domain.endswith(".gov"):
            score += 28.0
        elif domain.endswith(".org"):
            score += 8.0

        query_words = {
            word
            for word in re.findall(r"[a-z0-9]+", question.lower())
            if len(word) > 2
        }
        score += sum(
            2.0 for word in query_words if word in normalized
        )
        score += min(len(body), 350) / 100
        return score


    def _decode_duckduckgo_url(self, value: str) -> str:
        value = html.unescape(value).strip()
        parsed = urlparse(value)

        if "duckduckgo.com" in parsed.netloc:
            target = parse_qs(parsed.query).get("uddg", [""])[0]
            if target:
                return unquote(target)

        return value

    def _duckduckgo_html_search(
        self,
        query: str,
    ) -> list[dict[str, str]]:
        payload = urlencode(
            {
                "q": query,
                "kl": "us-en",
            }
        ).encode("utf-8")

        raw = self._duckduckgo_fetch(
            "https://html.duckduckgo.com/html/",
            payload,
        )
        results = self._parse_duckduckgo_html(raw) if raw else []
        if results:
            return results

        # Cloud servers are often refused by the main HTML endpoint; the lite page is more lenient.
        raw = self._duckduckgo_fetch(
            "https://lite.duckduckgo.com/lite/",
            payload,
        )
        results = self._parse_duckduckgo_lite(raw) if raw else []
        if not results:
            LOG.warning("DuckDuckGo returned no results for %r", query)
        return results

    def _duckduckgo_fetch(self, url: str, payload: bytes) -> str:
        if not _ddg_available():
            return ""
        request = Request(
            url,
            data=payload,
            method="POST",
            headers={
                "User-Agent": USER_AGENT,
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        try:
            with urlopen(
                request,
                timeout=self.settings.web_timeout_seconds,
            ) as response:
                return response.read(1_500_000).decode(
                    "utf-8",
                    errors="replace",
                )
        except HTTPError as exc:
            LOG.warning("DuckDuckGo request to %s refused: HTTP %s", url, exc.code)
            return ""
        except Exception as exc:
            LOG.warning("DuckDuckGo request to %s failed: %r", url, exc)
            _mark_ddg_unreachable()
            return ""

    def _parse_duckduckgo_lite(self, raw: str) -> list[dict[str, str]]:
        soup = BeautifulSoup(raw, "html.parser")
        results: list[dict[str, str]] = []
        for anchor in soup.select("a.result-link"):
            url = self._decode_duckduckgo_url(str(anchor.get("href", "")))
            if not url.startswith(("http://", "https://")):
                continue
            snippet = ""
            row = anchor.find_parent("tr")
            for sibling in (row.find_next_siblings("tr") if row else [])[:2]:
                cell = sibling.select_one("td.result-snippet")
                if cell:
                    snippet = cell.get_text(" ", strip=True)
                    break
            results.append(
                {
                    "title": anchor.get_text(" ", strip=True),
                    "url": url,
                    "snippet": html.unescape(snippet),
                }
            )
            if len(results) >= self.settings.search_results:
                break
        return results

    def _parse_duckduckgo_html(self, raw: str) -> list[dict[str, str]]:
        soup = BeautifulSoup(raw, "html.parser")
        results: list[dict[str, str]] = []

        for result in soup.select(".result"):
            anchor = result.select_one(
                ".result__a"
            )
            if anchor is None:
                continue

            url = self._decode_duckduckgo_url(
                str(anchor.get("href", ""))
            )
            if not url.startswith(("http://", "https://")):
                continue

            snippet_element = result.select_one(
                ".result__snippet"
            )
            snippet = (
                snippet_element.get_text(
                    " ",
                    strip=True,
                )
                if snippet_element
                else ""
            )

            results.append(
                {
                    "title": anchor.get_text(
                        " ",
                        strip=True,
                    ),
                    "url": url,
                    "snippet": html.unescape(snippet),
                }
            )

            if len(results) >= self.settings.search_results:
                break

        return results


    def _duckduckgo_instant_answer(
        self,
        question: str,
    ) -> list[dict[str, Any]]:
        query = urlencode(
            {
                "q": question,
                "format": "json",
                "no_html": 1,
                "skip_disambig": 0,
                "no_redirect": 1,
            }
        )
        url = f"https://api.duckduckgo.com/?{query}"

        request = Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            },
        )

        if not _ddg_available():
            return []
        try:
            with urlopen(
                request,
                timeout=self.settings.web_timeout_seconds,
            ) as response:
                payload = json.loads(
                    response.read().decode("utf-8")
                )
        except HTTPError as exc:
            LOG.warning("DuckDuckGo instant answer refused: HTTP %s", exc.code)
            return []
        except Exception as exc:
            LOG.warning("DuckDuckGo instant answer failed: %r", exc)
            _mark_ddg_unreachable()
            return []

        results: list[dict[str, Any]] = []

        abstract = str(payload.get("AbstractText", "")).strip()
        abstract_url = str(payload.get("AbstractURL", "")).strip()
        heading = str(payload.get("Heading", "")).strip()

        if abstract and abstract_url:
            results.append(
                {
                    "title": heading or "DuckDuckGo instant answer",
                    "url": abstract_url,
                    "snippet": abstract,
                    "content": abstract,
                    "score": 24.0,
                    "authoritative": self._is_authoritative(
                        abstract_url
                    ),
                    "source_type": "Instant-answer source",
                    "read_success": True,
                    "evidence_origin": "duckduckgo_instant",
                }
            )

        def collect_topics(items: list[Any]) -> None:
            for item in items:
                if not isinstance(item, dict):
                    continue

                nested = item.get("Topics")
                if isinstance(nested, list):
                    collect_topics(nested)
                    continue

                topic_text = str(
                    item.get("Text", "")
                ).strip()
                topic_url = str(
                    item.get("FirstURL", "")
                ).strip()

                if topic_text and topic_url:
                    results.append(
                        {
                            "title": topic_text[:110],
                            "url": topic_url,
                            "snippet": topic_text,
                            "content": topic_text,
                            "score": 12.0,
                            "authoritative": self._is_authoritative(
                                topic_url
                            ),
                            "source_type": "Related topic",
                            "read_success": True,
                            "evidence_origin": "duckduckgo_instant",
                        }
                    )

        collect_topics(payload.get("RelatedTopics", []))
        return results[:5]

    def _wikipedia_search(
        self,
        question: str,
    ) -> list[dict[str, Any]]:
        subject = self._primary_subject(question)
        focus = " ".join(sorted(self._focus_terms(question)))
        wikipedia_query = (
            f"{subject} {focus} astronomy"
            if subject
            else f"{self._normalized_question(question)} astronomy"
        )

        search_query = urlencode(
            {
                "action": "query",
                "list": "search",
                "srsearch": wikipedia_query,
                "srlimit": 5,
                "format": "json",
                "utf8": 1,
            }
        )
        search_url = (
            "https://en.wikipedia.org/w/api.php?"
            f"{search_query}"
        )

        request = Request(
            search_url,
            headers={
                "User-Agent": WIKIMEDIA_USER_AGENT,
                "Accept": "application/json",
            },
        )

        try:
            with urlopen(
                request,
                timeout=self.settings.web_timeout_seconds,
            ) as response:
                payload = json.loads(
                    response.read().decode("utf-8")
                )
        except Exception as exc:
            LOG.warning("Wikipedia request failed: %r", exc)
            return []

        search_items = (
            payload.get("query", {})
            .get("search", [])
        )
        if not search_items:
            return []

        page_ids = [
            str(item.get("pageid"))
            for item in search_items
            if item.get("pageid") is not None
        ]
        if not page_ids:
            return []

        extract_query = urlencode(
            {
                "action": "query",
                "pageids": "|".join(page_ids),
                "prop": "extracts|info",
                "exintro": 1,
                "explaintext": 1,
                "inprop": "url",
                "format": "json",
                "utf8": 1,
            }
        )
        extract_url = (
            "https://en.wikipedia.org/w/api.php?"
            f"{extract_query}"
        )

        request = Request(
            extract_url,
            headers={
                "User-Agent": WIKIMEDIA_USER_AGENT,
                "Accept": "application/json",
            },
        )

        try:
            with urlopen(
                request,
                timeout=self.settings.web_timeout_seconds,
            ) as response:
                extract_payload = json.loads(
                    response.read().decode("utf-8")
                )
        except Exception as exc:
            LOG.warning("Wikipedia request failed: %r", exc)
            return []

        pages = (
            extract_payload.get("query", {})
            .get("pages", {})
        )

        results: list[dict[str, Any]] = []
        for page_id in page_ids:
            page = pages.get(page_id, {})
            title = str(page.get("title", "")).strip()
            extract = str(page.get("extract", "")).strip()
            full_url = str(page.get("fullurl", "")).strip()

            if not title or not extract or not full_url:
                continue

            results.append(
                {
                    "title": f"Wikipedia — {title}",
                    "url": full_url,
                    "snippet": extract[:500],
                    "content": extract[
                        : self.settings.page_character_limit
                    ],
                    "score": 16.0,
                    "authoritative": False,
                    "source_type": "Reference overview",
                    "read_success": True,
                    "evidence_origin": "wikipedia_api",
                }
            )

        return [
            item
            for item in results
            if self._is_relevant_source(item, question)
        ]

    def _snippet_evidence(
        self,
        results: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        evidence: list[dict[str, Any]] = []

        for index, source in enumerate(
            results[: self.settings.pages_to_read],
            start=1,
        ):
            snippet = str(source.get("snippet", "")).strip()
            if len(snippet) < 40:
                continue

            evidence.append(
                {
                    **source,
                    "index": index,
                    "content": snippet,
                    "read_success": False,
                    "source_type": (
                        "Authoritative search snippet"
                        if source.get("authoritative")
                        else "Search-result snippet"
                    ),
                    "evidence_origin": "search_snippet",
                }
            )

        return evidence

    def _deduplicate_evidence(
        self,
        items: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        seen_text: set[str] = set()

        for item in items:
            url = str(item.get("url", "")).strip()
            content = re.sub(
                r"\W+",
                " ",
                str(item.get("content", "")).lower(),
            ).strip()

            content_key = content[:300]
            if url and url in seen_urls:
                continue
            if content_key and content_key in seen_text:
                continue

            if url:
                seen_urls.add(url)
            if content_key:
                seen_text.add(content_key)

            result.append(item)

        for index, item in enumerate(result, start=1):
            item["index"] = index

        return result

    def collect_resilient_evidence(
        self,
        question: str,
    ) -> tuple[list[dict[str, Any]], dict[str, int]]:
        search_results = self.search(question)
        fully_read: list[dict[str, Any]] = []

        pages = self._run_parallel(
            self._read_page,
            search_results[: self.settings.pages_to_read],
            lambda source: {
                **source,
                "content": source.get("snippet", ""),
                "read_success": False,
            },
        )
        for page in pages:
            if page.get("content"):
                page["source_type"] = (
                    "Authoritative / primary"
                    if page.get("authoritative")
                    else "Web source"
                )
                page["evidence_origin"] = (
                    "full_page"
                    if page.get("read_success")
                    else "search_snippet"
                )
                fully_read.append(page)

        instant, wikipedia = self._run_parallel(
            lambda task: task(question),
            [
                self._duckduckgo_instant_answer,
                self._wikipedia_search,
            ],
            [],
        )
        snippets = self._snippet_evidence(search_results)

        combined = self._deduplicate_evidence(
            fully_read + instant + wikipedia + snippets
        )

        usable = [
            item
            for item in combined
            if (
                len(str(item.get("content", "")).strip()) >= 40
                and self._is_relevant_source(item, question)
            )
        ][
            : max(
                self.settings.pages_to_read,
                8,
            )
        ]

        statistics = {
            "search_results": len(search_results),
            "full_pages": sum(
                bool(item.get("read_success"))
                for item in fully_read
            ),
            "instant_answers": len(instant),
            "wikipedia_extracts": len(wikipedia),
            "snippet_sources": len(snippets),
            "usable_sources": len(usable),
        }

        return usable, statistics

    def search(
        self,
        question: str,
    ) -> list[dict[str, Any]]:
        queries = self._search_queries(question)

        collected: list[dict[str, Any]] = []
        seen: set[str] = set()

        for results in self._run_parallel(
            self._duckduckgo_html_search,
            list(queries),
            [],
        ):
            for result in results:
                url = str(result.get("url", "")).strip()

                if not url or url in seen:
                    continue

                seen.add(url)
                collected.append(
                    {
                        "title": str(
                            result.get("title", "")
                        ).strip()
                        or self._domain(url),
                        "url": url,
                        "snippet": html.unescape(
                            str(
                                result.get("snippet", "")
                            )
                        ).strip(),
                    }
                )

        for item in collected:
            item["score"] = self._quality_score(
                item,
                question,
            )
            item["authoritative"] = (
                self._is_authoritative(item["url"])
            )

        collected = [
            item
            for item in collected
            if self._is_relevant_source(item, question)
        ]
        collected.sort(
            key=lambda item: (
                -item["score"],
                not item["authoritative"],
            )
        )
        return collected[: self.settings.search_results]

    def _clean_page_text(
        self,
        raw_html: str,
    ) -> str:
        soup = BeautifulSoup(raw_html, "html.parser")

        for element in soup(
            [
                "script",
                "style",
                "noscript",
                "svg",
                "nav",
                "footer",
                "header",
                "form",
                "aside",
            ]
        ):
            element.decompose()

        article = (
            soup.find("article")
            or soup.find("main")
            or soup.body
            or soup
        )

        blocks = []
        for element in article.find_all(
            ["h1", "h2", "h3", "p", "li"]
        ):
            value = " ".join(
                element.get_text(" ", strip=True).split()
            )
            if len(value) >= 35:
                blocks.append(value)

        text = "\n".join(blocks)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text[: self.settings.page_character_limit]

    @staticmethod
    def _is_public_web_url(url: str) -> bool:
        """Only read http(s) pages on public hosts (never localhost or private networks)."""
        try:
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                return False
            for info in socket.getaddrinfo(parsed.hostname, None):
                address = ipaddress.ip_address(info[4][0])
                if (address.is_private or address.is_loopback or address.is_link_local
                        or address.is_reserved or address.is_multicast or address.is_unspecified):
                    return False
            return True
        except Exception:
            return False

    def _read_page(
        self,
        source: dict[str, Any],
    ) -> dict[str, Any]:
        if not self._is_public_web_url(source.get("url", "")):
            return {
                **source,
                "content": source.get("snippet", ""),
                "read_success": False,
            }
        request = Request(
            source["url"],
            headers={
                "User-Agent": USER_AGENT,
                "Accept": (
                    "text/html,application/xhtml+xml,"
                    "application/xml;q=0.9,*/*;q=0.8"
                ),
            },
        )

        try:
            with urlopen(
                request,
                timeout=self.settings.web_timeout_seconds,
            ) as response:
                content_type = response.headers.get(
                    "Content-Type",
                    "",
                ).lower()

                if "text/html" not in content_type:
                    return {
                        **source,
                        "content": source["snippet"],
                        "read_success": False,
                    }

                raw = response.read(
                    1_500_000
                ).decode(
                    "utf-8",
                    errors="replace",
                )
        except Exception:
            return {
                **source,
                "content": source["snippet"],
                "read_success": False,
            }

        extracted = self._clean_page_text(raw)
        return {
            **source,
            "content": extracted or source["snippet"],
            "read_success": bool(extracted),
        }

    def collect_evidence(
        self,
        question: str,
    ) -> list[dict[str, Any]]:
        evidence, _ = self.collect_resilient_evidence(question)
        return evidence

    def _local_resources(
        self,
        question: str,
    ) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
        matches = self.local_question_service.search(
            question,
            limit=7,
        )

        resources = []
        seen = set()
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

    def _evidence_prompt(
        self,
        question: str,
        evidence: list[dict[str, Any]],
        local_matches: list[dict[str, Any]],
    ) -> str:
        evidence_text = "\n\n".join(
            f"""SOURCE [{source['index']}]
TITLE: {source['title']}
DOMAIN: {self._domain(source['url'])}
URL: {source['url']}
AUTHORITATIVE: {source['authoritative']}
CONTENT:
{source['content']}"""
            for source in evidence
        )

        return f"""
You are the research-answering engine for the Sohogi Space Intelligence
Platform. Answer using ONLY the evidence supplied below.

USER QUESTION:
{question}

STRICT RULES:
1. Answer the exact question, including comparisons, relationships and
   hypothetical conditions.
2. Never replace the requested question with a generic definition.
3. Every major factual claim must contain source markers such as [1] or [2].
4. A source marker may be used only when that source directly supports the
   claim.
5. Prefer authoritative sources, but compare multiple sources.
6. If sources disagree, explain the disagreement and cite both sides.
7. If the evidence does not answer the question, say that evidence is
   insufficient. Never guess.
8. For hypothetical questions, state assumptions and distinguish established
   physics from inference.
9. Do not invent citations, URLs, figures, dates, missions or quotations.
10. Use clear language first, followed by concise technical detail.
11. The exact subject of the question is "{self._primary_subject(question) or 'the requested topic'}".
12. Never mention Sohogi records, local lessons, typos, or an inferred different
    question unless the user explicitly asked about them.
13. Every reasoning-summary item must describe evidence relevant to the exact
    user question. Do not discuss unrelated topics.

RETURN VALID JSON ONLY:
{{
  "direct_answer": "2-5 sentences with [source] citations",
  "explanation": "Detailed explanation with [source] citations",
  "important_nuance": "Assumptions, uncertainty or disagreement",
  "reasoning_summary": [
    "A concise evidence-checking step. Do not reveal hidden chain-of-thought.",
    "A second concise step explaining how the displayed evidence supports the answer."
  ],
  "confidence": "high|medium|low",
  "confidence_reason": "Why this confidence is justified",
  "key_points": [
    "A useful point with citation [1]"
  ]
}}

WEB EVIDENCE:
{evidence_text}

""".strip()

    def _parse_model_json(
        self,
        value: str,
    ) -> dict[str, Any]:
        value = value.strip()
        value = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            value,
            flags=re.I,
        ).strip()

        try:
            result = json.loads(value)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", value, flags=re.S)
            if not match:
                raise LocalResearchError(
                    "The local model did not return valid structured JSON."
                )
            try:
                result = json.loads(match.group(0))
            except json.JSONDecodeError as exc:
                raise LocalResearchError(
                    "The local model returned malformed JSON."
                ) from exc

        if not isinstance(result, dict):
            raise LocalResearchError(
                "The local model returned an unexpected response."
            )
        return result

    def _run_parallel(
        self,
        func: Any,
        items: list[Any],
        default: Any,
    ) -> list[Any]:
        """Run func on every item at once and keep the order.

        Anything still running after twice the web timeout is skipped (its result
        becomes ``default``), so one slow site can't hold up the whole answer.
        """
        if not items:
            return []
        pool = ThreadPoolExecutor(max_workers=min(6, len(items)))
        futures = [pool.submit(func, item) for item in items]
        wait(futures, timeout=self.settings.web_timeout_seconds * 2)
        pool.shutdown(wait=False, cancel_futures=True)
        results = []
        for item, future in zip(items, futures):
            if future.done() and future.exception() is None:
                results.append(future.result())
            else:
                results.append(default(item) if callable(default) else default)
        return results

    def _model_answer(
        self,
        question: str,
        evidence: list[dict[str, Any]],
        local_matches: list[dict[str, Any]],
    ) -> dict[str, Any]:
        response_schema = {
            "type": "object",
            "properties": {
                "direct_answer": {
                    "type": "string",
                },
                "explanation": {
                    "type": "string",
                },
                "important_nuance": {
                    "type": "string",
                },
                "reasoning_summary": {
                    "type": "array",
                    "items": {
                        "type": "string",
                    },
                    "minItems": 2,
                    "maxItems": 6,
                },
                "confidence": {
                    "type": "string",
                    "enum": ["high", "medium", "low"],
                },
                "confidence_reason": {
                    "type": "string",
                },
                "key_points": {
                    "type": "array",
                    "items": {
                        "type": "string",
                    },
                },
            },
            "required": [
                "direct_answer",
                "explanation",
                "important_nuance",
                "reasoning_summary",
                "confidence",
                "confidence_reason",
                "key_points",
            ],
        }

        if self.settings.uses_gemini:
            return self._gemini_answer(question, evidence, local_matches)

        payload = {
            "model": self.settings.ollama_model,
            "stream": False,
            "think": False,
            "format": response_schema,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a cautious scientific research assistant. "
                        "Use only the supplied evidence. Never reveal hidden "
                        "chain-of-thought. Return only the requested structured "
                        "answer and a short user-facing evidence summary."
                    ),
                },
                {
                    "role": "user",
                    "content": self._evidence_prompt(
                        question,
                        evidence,
                        local_matches,
                    ),
                },
            ],
            "options": {
                "temperature": 0.1,
                "num_predict": 1400,
            },
            "keep_alive": "10m",
        }

        response = self._json_request(
            url=f"{self.settings.ollama_url}/api/chat",
            method="POST",
            payload=payload,
        )
        content = str(
            response.get("message", {}).get("content", "")
        )
        return self._parse_model_json(content)

    def _gemini_answer(
        self,
        question: str,
        evidence: list[dict[str, Any]],
        local_matches: list[dict[str, Any]],
    ) -> dict[str, Any]:
        payload = {
            "systemInstruction": {
                "parts": [
                    {
                        "text": (
                            "You are a cautious scientific research assistant. "
                            "Use only the supplied evidence. Never reveal hidden "
                            "chain-of-thought. Return only the requested JSON object."
                        )
                    }
                ]
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": self._evidence_prompt(
                                question,
                                evidence,
                                local_matches,
                            )
                        }
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 2048,
                "responseMimeType": "application/json",
            },
        }
        body = self._gemini_generate(payload)

        try:
            parts = body["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LocalResearchError(
                "Gemini did not return an answer for this question."
            ) from exc
        content = "".join(
            str(part.get("text", ""))
            for part in parts
            if not part.get("thought")
        )
        return self._parse_model_json(content)

    # Tried in order after the configured model when Google says a model is busy (503),
    # over its free limit (429) or unknown (404). Free-tier limits are counted per model.
    GEMINI_BACKUP_MODELS = ("gemini-flash-lite-latest", "gemini-2.5-flash", "gemini-2.5-flash-lite")

    def _gemini_generate(self, payload: dict[str, Any]) -> dict[str, Any]:
        import time

        models = [self.settings.gemini_model] + [
            model
            for model in self.GEMINI_BACKUP_MODELS
            if model != self.settings.gemini_model
        ]
        last_code = 0
        for model in models:
            for attempt in range(2):
                request = Request(
                    "https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model}:generateContent",
                    data=json.dumps(payload).encode("utf-8"),
                    method="POST",
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": self.settings.gemini_api_key,
                    },
                )
                try:
                    with urlopen(
                        request,
                        timeout=self.settings.timeout_seconds,
                    ) as response:
                        return json.loads(response.read().decode("utf-8"))
                except HTTPError as exc:
                    last_code = exc.code
                    detail = exc.read().decode("utf-8", errors="replace")
                    LOG.warning("Gemini %s returned HTTP %s: %s", model, exc.code, detail[:200])
                    if exc.code in (500, 503) and attempt == 0:
                        time.sleep(2)
                        continue  # busy: one quick retry on the same model
                    if exc.code in (404, 429, 500, 503):
                        break  # try the next model
                    raise LocalResearchError(
                        f"Gemini returned HTTP {exc.code}: {detail[:350]}"
                    ) from exc
                except URLError as exc:
                    raise LocalResearchError(
                        "The Gemini API is not reachable right now."
                    ) from exc
                except json.JSONDecodeError as exc:
                    raise LocalResearchError(
                        "Gemini returned invalid JSON."
                    ) from exc

        if last_code == 429:
            raise LocalResearchError(
                "Ask Space has reached its free question limit for now. "
                "Please try again a little later."
            )
        raise LocalResearchError(
            "Google's AI models are very busy right now. Please try again in a minute."
        )

    def _validate_citations(
        self,
        answer: dict[str, Any],
        source_count: int,
    ) -> None:
        combined = " ".join(
            [
                str(answer.get("direct_answer", "")),
                str(answer.get("explanation", "")),
                str(answer.get("important_nuance", "")),
                " ".join(
                    str(item)
                    for item in answer.get("key_points", [])
                ),
            ]
        )

        references = [
            int(value)
            for value in re.findall(r"\[(\d+)\]", combined)
        ]

        if references and max(references) > source_count:
            raise LocalResearchError(
                "The model cited a source that was not supplied."
            )

        if (
            answer.get("confidence") in {"high", "medium"}
            and not references
        ):
            answer["confidence"] = "low"
            answer["confidence_reason"] = (
                "The generated answer contained no verifiable source markers."
            )

    def _answer_text(
        self,
        result: dict[str, Any],
    ) -> str:
        key_points = result.get("key_points") or []
        bullet_text = "\n".join(
            f"- {point}" for point in key_points
        )

        return "\n\n".join(
            section
            for section in [
                f"Direct answer:\n{result.get('direct_answer', '')}",
                f"Why:\n{result.get('explanation', '')}",
                (
                    "Important nuance:\n"
                    f"{result.get('important_nuance', '')}"
                ),
                (
                    f"Key points:\n{bullet_text}"
                    if bullet_text
                    else ""
                ),
            ]
            if section.strip()
        )

    def _video_links(
        self,
        question: str,
    ) -> list[dict[str, str]]:
        searches = [
            (
                "Official agency videos",
                f"{question} NASA ESA ISRO JAXA",
            ),
            (
                "University and observatory videos",
                f"{question} university observatory astronomy",
            ),
        ]
        return [
            {
                "title": title,
                "channel": "YouTube search",
                "description": query,
                "thumbnail": "",
                "url": (
                    "https://www.youtube.com/results"
                    f"?search_query={quote_plus(query)}"
                ),
            }
            for title, query in searches
        ]


    def _serialize_sources(
        self,
        evidence: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        return [
            {
                "index": source["index"],
                "title": source["title"],
                "url": source["url"],
                "authoritative": source.get("authoritative", False),
                "source_type": source["source_type"],
                "read_success": source.get("read_success", False),
                "snippet": source["snippet"],
            }
            for source in evidence
        ]

    def _build_final_result(
        self,
        *,
        question: str,
        result: dict[str, Any],
        evidence: list[dict[str, Any]],
        local_matches: list[dict[str, Any]],
        local_resources: list[dict[str, str]],
        include_videos: bool,
    ) -> dict[str, Any]:
        self._validate_citations(result, len(evidence))

        confidence = str(
            result.get("confidence", "low")
        ).lower()
        if confidence not in {"high", "medium", "low"}:
            confidence = "low"

        authoritative_count = sum(
            bool(item["authoritative"])
            for item in evidence
        )
        if confidence == "high" and authoritative_count < 2:
            confidence = "medium"

        sources = self._serialize_sources(evidence)

        official = [
            {
                "title": source["title"],
                "description": source["source_type"],
                "url": source["url"],
            }
            for source in sources
            if source["authoritative"]
        ]
        research = [
            {
                "title": source["title"],
                "description": source["source_type"],
                "url": source["url"],
            }
            for source in sources
            if not source["authoritative"]
        ]

        citation_supports = [
            {
                "text": (
                    "The generated answer references this source directly."
                ),
                "source_indices": [source["index"]],
            }
            for source in sources
        ]

        raw_reasoning_summary = result.get(
            "reasoning_summary",
            [],
        )
        if isinstance(raw_reasoning_summary, list):
            reasoning_summary = [
                str(item).strip()
                for item in raw_reasoning_summary
                if str(item).strip()
            ]
        elif str(raw_reasoning_summary).strip():
            reasoning_summary = [
                str(raw_reasoning_summary).strip()
            ]
        else:
            reasoning_summary = [
                "The displayed sources were compared for relevance to the exact question.",
                "Authoritative evidence was prioritized and citation numbers were validated.",
                "The final response was generated only from the collected evidence.",
            ]

        subject = self._primary_subject(question)
        focus_terms = self._focus_terms(question)
        subject_aliases = {
            "sun": {"sun", "solar"},
            "moon": {"moon", "lunar"},
            "earth": {"earth", "terrestrial"},
            "mars": {"mars", "martian"},
            "star": {"star", "stellar"},
            "black hole": {"black hole", "event horizon"},
            "rocket": {"rocket", "launch vehicle"},
            "spacecraft": {"spacecraft", "probe", "satellite"},
        }.get(subject, {subject} if subject else set())

        cleaned_reasoning = []
        for item in reasoning_summary:
            normalized_item = self._normalized_question(item)
            if (
                "sohogi" in normalized_item
                and "sohogi" not in self._normalized_question(question)
            ):
                continue

            mentions_subject = any(
                alias and alias in normalized_item
                for alias in subject_aliases
            )
            mentions_focus = any(
                term in normalized_item
                for term in focus_terms
            )

            if subject and not mentions_subject and not mentions_focus:
                continue

            cleaned_reasoning.append(item)

        if len(cleaned_reasoning) < 2:
            source_titles = ", ".join(
                source["title"][:55]
                for source in sources[:3]
            )
            cleaned_reasoning = [
                (
                    f"The research pipeline kept only sources directly related "
                    f"to '{subject or question}'."
                ),
                (
                    f"The answer was synthesized from the displayed evidence"
                    f"{f': {source_titles}' if source_titles else ''}."
                ),
                "Citation numbers and source relevance were checked before the final response.",
            ]

        reasoning_summary = cleaned_reasoning[:6]

        answer_text = self._answer_text(result)
        subject = self._primary_subject(question)
        normalized_answer = self._normalized_question(answer_text)
        if subject and subject not in normalized_answer:
            raise LocalResearchError(
                "The local model produced an answer that did not address "
                f"the requested subject '{subject}'. Please retry."
            )

        return {
            "question": question,
            "answer": answer_text,
            "answer_mode": (
                f"Free web search + Gemini ({self.settings.gemini_model})"
                if self.settings.uses_gemini
                else f"Free web search + local Ollama ({self.settings.ollama_model})"
            ),
            "confidence": confidence,
            "confidence_note": (
                str(result.get("confidence_reason", "")).strip()
                or (
                    f"Built from {len(sources)} sources, including "
                    f"{authoritative_count} authoritative source(s)."
                )
            ),
            "reasoning_summary": reasoning_summary,
            "web_grounding_used": True,
            "search_queries": [
                question,
                (
                    f"{question} official space agency "
                    "NASA ESA ISRO JAXA"
                ),
            ],
            "grounding_sources": sources,
            "citation_supports": citation_supports,
            "resources": {
                "sohogi": local_resources,
                "official": official,
                "research": research,
                "videos": [],
            },
            "videos": (
                self._video_links(question)
                if include_videos
                else []
            ),
            "matched_records": [
                {
                    "id": item["id"],
                    "title": item["title"],
                    "entity_type": item["entity_type"],
                    "score": item["score"],
                    "route": item["route"],
                }
                for item in local_matches
            ],
            "disclaimer": (
                "This answer was synthesized locally from live search "
                "evidence. The Research Notes panel is a concise summary, "
                "not the model's hidden chain-of-thought. Open cited pages "
                "before relying on critical scientific or engineering claims."
            ),
        }

    def stream_answer(
        self,
        question: str,
        *,
        search_web: bool = True,
        include_videos: bool = True,
    ):
        clean_question = question.strip()
        if len(clean_question) < 3:
            raise ValueError(
                "Please enter a more complete space-related question."
            )

        yield {
            "type": "status",
            "stage": "question",
            "message": "Understanding the question and identifying its intent.",
        }

        local_matches, local_resources = self._local_resources(
            clean_question
        )

        yield {
            "type": "status",
            "stage": "local",
            "message": (
                f"Found {len(local_matches)} related Sohogi knowledge record(s)."
            ),
        }

        if not search_web:
            yield {
                "type": "status",
                "stage": "local",
                "message": "Live web research is disabled; using local knowledge.",
            }
            local = self.local_question_service.answer(
                clean_question,
                use_ai=False,
            )
            local["web_grounding_used"] = False
            local["reasoning_summary"] = (
                "The answer came from the local Sohogi knowledge index."
            )
            local["videos"] = (
                self._video_links(clean_question)
                if include_videos
                else []
            )
            yield {
                "type": "complete",
                "result": local,
            }
            return

        yield {
            "type": "status",
            "stage": "search",
            "message": (
                "Searching DuckDuckGo, instant answers and Wikipedia."
            ),
        }

        evidence, statistics = self.collect_resilient_evidence(
            clean_question
        )

        yield {
            "type": "status",
            "stage": "search",
            "message": (
                f"Found {statistics['search_results']} web result(s), "
                f"{statistics['instant_answers']} instant-answer source(s), "
                f"and {statistics['wikipedia_extracts']} Wikipedia extract(s)."
            ),
        }

        yield {
            "type": "status",
            "stage": "reading",
            "message": (
                f"Prepared {statistics['usable_sources']} usable evidence "
                f"source(s); {statistics['full_pages']} full page(s) were read."
            ),
        }

        for source in evidence:
            yield {
                "type": "source",
                "source": {
                    "index": source["index"],
                    "title": source["title"],
                    "url": source["url"],
                    "authoritative": source.get(
                        "authoritative",
                        False,
                    ),
                    "source_type": source["source_type"],
                    "read_success": source.get(
                        "read_success",
                        False,
                    ),
                },
            }

        if not evidence:
            yield {
                "type": "error",
                "message": (
                    "No usable web, instant-answer, Wikipedia or snippet "
                    "evidence was available. Try rephrasing the question."
                ),
            }
            return

        authoritative_count = sum(
            bool(item["authoritative"])
            for item in evidence
        )

        yield {
            "type": "status",
            "stage": "validation",
            "message": (
                f"Prepared {len(evidence)} evidence source(s), including "
                f"{authoritative_count} authoritative source(s)."
            ),
        }

        yield {
            "type": "status",
            "stage": "model",
            "message": (
                f"Sending the evidence to "
                f"{self.settings.gemini_model if self.settings.uses_gemini else self.settings.ollama_model}."
            ),
        }

        yield {
            "type": "model_note",
            "message": (
                "The model is comparing source agreement, checking the exact "
                "question and preparing cited conclusions."
            ),
        }

        result = self._model_answer(
            clean_question,
            evidence,
            local_matches,
        )

        yield {
            "type": "status",
            "stage": "citations",
            "message": "Validating citation numbers and answer confidence.",
        }

        final_result = self._build_final_result(
            question=clean_question,
            result=result,
            evidence=evidence,
            local_matches=local_matches,
            local_resources=local_resources,
            include_videos=include_videos,
        )

        yield {
            "type": "reasoning_summary",
            "items": final_result["reasoning_summary"],
        }

        yield {
            "type": "status",
            "stage": "complete",
            "message": "Research completed successfully.",
        }

        yield {
            "type": "complete",
            "result": final_result,
        }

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

        local_matches, local_resources = self._local_resources(
            clean_question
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
                self._video_links(clean_question)
                if include_videos
                else []
            )
            return local

        evidence = self.collect_evidence(clean_question)
        if not evidence:
            return {
                "question": clean_question,
                "answer": (
                    "No usable evidence was available from DuckDuckGo, Wikipedia, "
                    "instant answers or search snippets. Try rephrasing the "
                    "question."
                ),
                "answer_mode": "insufficient web evidence",
                "confidence": "low",
                "confidence_note": (
                    f"Only {len(evidence)} usable source(s) were found."
                ),
                "web_grounding_used": False,
                "search_queries": [clean_question],
                "grounding_sources": evidence,
                "citation_supports": [],
                "resources": {
                    "sohogi": local_resources,
                    "official": [],
                    "research": [],
                    "videos": [],
                },
                "videos": (
                    self._video_links(clean_question)
                    if include_videos
                    else []
                ),
                "matched_records": [],
                "disclaimer": (
                    "Sohogi refused to generate an unsupported answer."
                ),
            }

        result = self._model_answer(
            clean_question,
            evidence,
            local_matches,
        )

        return self._build_final_result(
            question=clean_question,
            result=result,
            evidence=evidence,
            local_matches=local_matches,
            local_resources=local_resources,
            include_videos=include_videos,
        )

