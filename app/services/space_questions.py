from __future__ import annotations

import json
import math
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus
from urllib.request import Request, urlopen


STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "because", "been",
    "but", "by", "can", "could", "did", "do", "does", "for", "from",
    "had", "has", "have", "how", "i", "if", "in", "into", "is", "it",
    "its", "may", "might", "more", "of", "on", "or", "our", "should",
    "so", "than", "that", "the", "their", "then", "there", "these",
    "they", "this", "to", "was", "we", "were", "what", "when", "where",
    "which", "why", "will", "with", "would", "you", "your",
}


class SpaceQuestionService:
    def __init__(
        self,
        *,
        advanced_learning_service: Any,
        learning_service: Any,
        knowledge_service: Any,
        launch_systems_service: Any,
        spacecraft_service: Any,
        organization_service: Any,
    ) -> None:
        self.advanced_learning_service = advanced_learning_service
        self.learning_service = learning_service
        self.knowledge_service = knowledge_service
        self.launch_systems_service = launch_systems_service
        self.spacecraft_service = spacecraft_service
        self.organization_service = organization_service
        self._facts = self._load_verified_facts()
        self._documents = self._build_documents()
        self._document_frequency = self._build_document_frequency()


    def _load_verified_facts(self) -> list[dict[str, Any]]:
        path = Path(__file__).resolve().parents[1] / "data" / "verified_space_facts.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

    def _normalize_question(self, question: str) -> str:
        value = question.lower().strip()
        replacements = {
            "blackhole": "black hole",
            "blackholes": "black holes",
            "neares": "nearest",
            "detacted": "detected",
            "deatcted": "detected",
            "teh": "the",
            "space craft": "spacecraft",
        }
        for source, target in replacements.items():
            value = value.replace(source, target)
        value = re.sub(r"\s+", " ", value)
        return value

    def _detect_entities(self, question: str) -> set[str]:
        q = self._normalize_question(question)
        padded = f" {q} "
        entity_patterns = [
            ("black hole", ["black hole", "event horizon", "singularity"]),
            ("neutron star", ["neutron star", "pulsar", "magnetar"]),
            ("galaxy", ["galaxy", "andromeda", "milky way", "quasar"]),
            ("star", [" star ", "stellar"]),
            ("sun", [" sun ", "solar"]),
            ("earth", [" earth ", "earth's"]),
            ("mars", [" mars "]),
            ("venus", [" venus "]),
            ("mercury", [" mercury "]),
            ("jupiter", [" jupiter "]),
            ("saturn", [" saturn "]),
            ("pluto", [" pluto "]),
            ("planet", ["planet", "exoplanet"]),
            ("dwarf planet", ["dwarf planet"]),
            ("moon", [" moon ", "lunar"]),
            ("asteroid", ["asteroid", "near-earth object", " neo "]),
            ("comet", ["comet"]),
            ("meteor", [" meteor ", "shooting star"]),
            ("meteorite", ["meteorite"]),
            ("meteoroid", ["meteoroid"]),
            ("orbit", [" orbit ", "orbital", "geostationary", "elliptical", "circular orbit", "escape velocity"]),
            ("gravity", ["gravity", "gravitational"]),
            ("trajectory", ["trajectory", "gravity assist", "slingshot", "transfer orbit"]),
            ("rocket engine", ["rocket engine", "engine cycle", "combustion chamber", "staged combustion"]),
            ("launch vehicle", [" rocket ", "launch vehicle", "launcher", "staging"]),
            ("rocket fuel", ["rocket fuel", "propellant", "cryogenic", "methane", "solid fuel"]),
            ("propulsion", ["propulsion", "ion engine", "solar sail", "hall thruster"]),
            ("spacecraft", ["spacecraft", "satellite", "probe", "lander", "rover", " iss "]),
            ("human spaceflight", ["astronaut", "human spaceflight", "crew"]),
            ("space weather", ["space weather", "solar flare", "coronal mass ejection", " cme "]),
            ("entry landing", ["entry", "descent", "landing", "heat shield"]),
            ("space", [" space ", "vacuum"]),
            ("sound", [" sound ", "audio"]),
            ("temperature", ["temperature", "heat", "hot", "cold"]),
        ]
        return {
            entity
            for entity, patterns in entity_patterns
            if any(pattern in padded for pattern in patterns)
        }

    def _detect_entity(self, question: str) -> str | None:
        entities = self._detect_entities(question)
        priority = [
            "black hole",
            "neutron star",
            "galaxy",
            "star",
            "planet",
            "moon",
            "asteroid",
            "comet",
            "rocket engine",
            "launch vehicle",
            "spacecraft",
            "orbit",
            "gravity",
            "rocket fuel",
            "propulsion",
            "trajectory",
            "human spaceflight",
            "space weather",
            "entry landing",
            "space",
            "sound",
            "earth",
            "mars",
            "venus",
            "mercury",
            "jupiter",
            "saturn",
            "pluto",
            "sun",
            "meteor",
            "meteorite",
            "meteoroid",
            "temperature",
            "dwarf planet",
        ]
        return next(
            (entity for entity in priority if entity in entities),
            None,
        )

    def _detect_intents(self, question: str) -> set[str]:
        q = self._normalize_question(question)
        intents: set[str] = set()

        phrase_mapping = {
            "nearest": ["nearest", "closest"],
            "largest": ["largest", "biggest"],
            "massive": ["most massive"],
            "distance": ["distance", "how far", "light-year", "away"],
            "definition": ["what is", "define", "meaning of", "explain what"],
            "detected": ["detected", "discovered", "found"],
            "future": [
                "will ",
                "going to",
                "eventually",
                "in the future",
                "end up",
            ],
            "transformation": [
                "become",
                "turn into",
                "change into",
                "end as",
                "end up as",
            ],
            "stellar_evolution": [
                "future of the sun",
                "star evolution",
                "stellar evolution",
                "when the sun dies",
                "end of its life",
            ],
            "how": ["how"],
            "why": ["why"],
            "when": ["when"],
            "closest": ["closest"],
            "cause": ["cause", "causes"],
            "explanation": ["explain", "why"],
            "relationship": ["same side", "locked", "faces earth"],
            "evidence": ["evidence", "how do we know"],
            "composition": ["made of", "composition", "contains"],
            "temperature": ["hotter", "hottest", "temperature"],
            "comparison": ["difference", "vs", "versus", "compared"],
            "classification": ["classified", "dwarf planet", "not a planet"],
            "design": ["design", "stages", "staging"],
            "physics": ["newton", "momentum", "push against"],
            "reuse": ["reuse", "reusable"],
            "duration": ["how long", "months", "years"],
            "how_long": ["how long"],
            "difficulty": ["difficult", "hard", "challenge"],
            "speed": ["how fast", "speed"],
            "misconception": ["suck everything", "vacuum cleaner"],
            "rotation": ["rotate", "rotation", "same side"],
        }

        for intent, phrases in phrase_mapping.items():
            if any(phrase in q for phrase in phrases):
                intents.add(intent)

        counterfactual_phrases = [
            "what if",
            "what will happen if",
            "what would happen if",
            "if the",
            "if earth",
            "instead of",
            "changes shape",
            "became",
            "were perfectly",
        ]
        if any(phrase in q for phrase in counterfactual_phrases):
            intents.add("counterfactual")
            intents.add("future_effect")

        if any(phrase in q for phrase in [
            "circular orbit",
            "round instead of elliptical",
            "orbit changes shape",
            "perfect circle",
        ]):
            intents.add("orbit_shape")

        # A yes/no question begins with an auxiliary verb. "What is..." is
        # therefore not incorrectly treated as yes/no.
        if re.match(
            r"^(is|are|was|were|will|would|can|could|does|do|did|has|have|had)\b",
            q,
        ):
            intents.add("yes_no")

        return intents

    def _fact_score(
        self,
        fact: dict[str, Any],
        question: str,
        entities: set[str],
        intents: set[str],
    ) -> float:
        q = self._normalize_question(question)
        score = 0.0

        fact_entities = {
            entity
            for entity in fact.get(
                "entities",
                [fact.get("entity", "")],
            )
            if entity
        }

        if entities:
            # The fact must cover every entity explicitly requested.
            if not entities.issubset(fact_entities):
                return -100.0

            # A fact containing extra entities can answer only when those
            # additional subjects/targets are explicitly named by aliases.
            extra_entities = fact_entities - entities
            if extra_entities:
                aliases = [
                    *fact.get("subject_aliases", []),
                    *fact.get("target_aliases", []),
                ]
                if not aliases or not any(alias in q for alias in aliases):
                    return -100.0

            score += len(entities) * 12.0

        exact_pattern = False
        for pattern in fact.get("question_patterns", []):
            if self._normalize_question(pattern) in q:
                exact_pattern = True
                score += 45.0

        for alias in fact.get("aliases", []):
            if self._normalize_question(alias) in q:
                score += 9.0

        if fact.get("subject_aliases") and any(
            alias in q
            for alias in fact["subject_aliases"]
        ):
            score += 12.0

        if fact.get("target_aliases") and any(
            alias in q
            for alias in fact["target_aliases"]
        ):
            score += 12.0

        fact_intents = set(fact.get("intents", []))
        score += len(intents & fact_intents) * 8.0

        relationship_intents = {
            "future",
            "transformation",
            "yes_no",
            "stellar_evolution",
            "counterfactual",
            "future_effect",
            "orbit_shape",
        }
        requested_relationship = intents & relationship_intents

        if requested_relationship and not requested_relationship.issubset(
            fact_intents
        ):
            return -100.0

        specific_intents = {
            "nearest",
            "largest",
            "massive",
            "distance",
            "detected",
            "when",
        }
        requested_specific = intents & specific_intents

        if requested_specific and not requested_specific.intersection(
            fact_intents
        ):
            return -100.0

        query_tokens = set(self._tokens(q))
        fact_tokens = set(self._tokens(self._flatten(fact)))
        score += len(query_tokens & fact_tokens) * 0.75

        if exact_pattern:
            score += 20.0

        return score

    def _find_verified_fact(
        self,
        question: str,
    ) -> dict[str, Any] | None:
        normalized = self._normalize_question(question)

        # First preference: explicit verified question patterns. This avoids
        # broad entity expansion from overriding an exact curated answer.
        exact_matches: list[tuple[int, dict[str, Any]]] = []

        for fact in self._facts:
            for pattern in fact.get("question_patterns", []):
                normalized_pattern = self._normalize_question(pattern)

                if normalized_pattern == normalized:
                    exact_matches.append(
                        (len(normalized_pattern) + 1000, fact)
                    )
                elif normalized_pattern in normalized:
                    exact_matches.append(
                        (len(normalized_pattern) + 500, fact)
                    )

        if exact_matches:
            exact_matches.sort(
                key=lambda item: item[0],
                reverse=True,
            )
            return dict(exact_matches[0][1])

        entities = self._detect_entities(normalized)
        intents = self._detect_intents(normalized)

        ranked = sorted(
            (
                (
                    self._fact_score(
                        fact,
                        normalized,
                        entities,
                        intents,
                    ),
                    fact,
                )
                for fact in self._facts
            ),
            key=lambda item: item[0],
            reverse=True,
        )

        if not ranked or ranked[0][0] < 24:
            return None

        return dict(ranked[0][1])

    def _verified_fact_response(
        self,
        question: str,
        fact: dict[str, Any],
        matches: list[dict[str, Any]],
    ) -> dict[str, Any]:
        answer = fact["answer"]
        if fact.get("assumptions"):
            answer += "\n\nAssumptions:\n" + "\n".join(
                f"- {item}" for item in fact["assumptions"]
            )

        if fact.get("details"):
            answer += "\n\nExpected effects:\n" + "\n".join(
                f"- {detail}" for detail in fact["details"]
            )

        resources = self._resource_links(question, matches)
        for source in fact.get("sources", []):
            resources["official"].insert(
                0,
                {
                    "title": source["title"],
                    "description": source.get("publisher", "Official source"),
                    "url": source["url"],
                },
            )

        return {
            "question": question.strip(),
            "answer": answer,
            "answer_mode": "verified Sohogi fact record",
            "confidence": fact.get("confidence", "high"),
            "confidence_note": (
                f"Matched a verified {fact.get('entity', 'space')} fact record "
                f"last reviewed on {fact.get('verified_at', 'an unspecified date')}."
            ),
            "matched_records": [
                {
                    "id": f"fact:{fact['id']}",
                    "title": fact["subject"],
                    "entity_type": "verified fact",
                    "score": 100.0,
                    "route": "",
                }
            ] + [
                {
                    "id": match["id"],
                    "title": match["title"],
                    "entity_type": match["entity_type"],
                    "score": match["score"],
                    "route": match["route"],
                }
                for match in matches[:5]
            ],
            "resources": resources,
            "disclaimer": (
                "Verified factual records are reviewed against the linked primary "
                "sources. Scientific records can still change when new discoveries "
                "or improved measurements are published."
            ),
        }

    def _tokens(self, text: str) -> list[str]:
        return [
            token
            for token in re.findall(r"[a-z0-9][a-z0-9+\-']*", text.lower())
            if len(token) > 1 and token not in STOP_WORDS
        ]

    def _flatten(self, value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, str):
            return value
        if isinstance(value, (int, float, bool)):
            return str(value)
        if isinstance(value, dict):
            return " ".join(
                f"{key} {self._flatten(item)}"
                for key, item in value.items()
            )
        if isinstance(value, list):
            return " ".join(self._flatten(item) for item in value)
        return str(value)

    def _document(
        self,
        *,
        document_id: str,
        title: str,
        entity_type: str,
        route: str,
        payload: dict[str, Any],
        official_url: str = "",
    ) -> dict[str, Any]:
        text = " ".join(
            [
                title,
                entity_type,
                self._flatten(payload),
            ]
        )
        tokens = self._tokens(text)
        return {
            "id": document_id,
            "title": title,
            "entity_type": entity_type,
            "route": route,
            "official_url": official_url,
            "payload": payload,
            "text": text,
            "tokens": tokens,
            "term_frequency": Counter(tokens),
        }

    def _build_documents(self) -> list[dict[str, Any]]:
        documents: list[dict[str, Any]] = []

        for item in self.advanced_learning_service.modules():
            documents.append(
                self._document(
                    document_id=f"advanced:{item['id']}",
                    title=item["title"],
                    entity_type="advanced lesson",
                    route=f"/advanced-space-academy#module-{item['id']}",
                    payload=item,
                )
            )

        for item in self.learning_service.topics():
            documents.append(
                self._document(
                    document_id=f"learning:{item['id']}",
                    title=item["title"],
                    entity_type="beginner lesson",
                    route=f"/learning-hub?topic={item['id']}",
                    payload=item,
                )
            )

        for item in self.knowledge_service.missions():
            official_link = item.get("official_link") or {}
            documents.append(
                self._document(
                    document_id=f"mission:{item['id']}",
                    title=item["name"],
                    entity_type="mission",
                    route=f"/missions-view/{item['id']}",
                    payload=item,
                    official_url=(
                        official_link.get("url")
                        or item.get("official_url", "")
                    ),
                )
            )

        for item in self.launch_systems_service.launch_vehicles():
            documents.append(
                self._document(
                    document_id=f"launcher:{item['id']}",
                    title=item["name"],
                    entity_type="launch vehicle",
                    route=f"/launch-vehicles-view/{item['id']}",
                    payload=item,
                    official_url=item.get("official_url", ""),
                )
            )

        for item in self.launch_systems_service.engines():
            documents.append(
                self._document(
                    document_id=f"engine:{item['id']}",
                    title=item["name"],
                    entity_type="rocket engine",
                    route=f"/engines-view/{item['id']}",
                    payload=item,
                    official_url=item.get("official_url", ""),
                )
            )

        for item in self.spacecraft_service.spacecraft():
            documents.append(
                self._document(
                    document_id=f"spacecraft:{item['id']}",
                    title=item["name"],
                    entity_type="spacecraft",
                    route="/spacecraft-view",
                    payload=item,
                    official_url=item.get("official_url", ""),
                )
            )

        for item in self.organization_service.organizations():
            documents.append(
                self._document(
                    document_id=f"organization:{item['id']}",
                    title=item["name"],
                    entity_type="organization",
                    route=f"/organizations-view/{item['id']}",
                    payload=item,
                    official_url=item.get("official_url", ""),
                )
            )

        return documents

    def _build_document_frequency(self) -> Counter[str]:
        frequency: Counter[str] = Counter()
        for document in self._documents:
            frequency.update(set(document["tokens"]))
        return frequency

    def _score(
        self,
        query_tokens: list[str],
        document: dict[str, Any],
        raw_query: str,
    ) -> float:
        if not query_tokens:
            return 0.0

        score = 0.0
        document_count = max(1, len(self._documents))
        title = document["title"].lower()
        text = document["text"].lower()
        normalized_query = raw_query.strip().lower()

        if normalized_query and normalized_query in title:
            score += 14.0
        elif normalized_query and normalized_query in text:
            score += 5.0

        query_counts = Counter(query_tokens)

        for token, query_frequency in query_counts.items():
            term_frequency = document["term_frequency"].get(token, 0)
            if not term_frequency:
                continue

            document_frequency = self._document_frequency.get(token, 1)
            inverse_document_frequency = math.log(
                (document_count + 1) / (document_frequency + 1)
            ) + 1.0

            score += (
                (1.0 + math.log(term_frequency))
                * inverse_document_frequency
                * query_frequency
            )

            if token in title:
                score += 2.5

        type_boosts = {
            "advanced lesson": 1.2,
            "beginner lesson": 1.05,
            "mission": 1.0,
            "launch vehicle": 1.0,
            "rocket engine": 1.0,
            "spacecraft": 1.0,
            "organization": 0.9,
        }
        return score * type_boosts.get(document["entity_type"], 1.0)


    def _entity_compatibility_bonus(
        self,
        requested_entity: str | None,
        document: dict[str, Any],
    ) -> float:
        if not requested_entity:
            return 0.0
        text = f" {document['text'].lower()} "
        aliases = {
            "black hole": ["black hole", "event horizon", "accretion"],
            "neutron star": ["neutron star", "pulsar", "magnetar"],
            "galaxy": ["galaxy", "galaxies", "quasar"],
            "star": [" star ", "stellar", "sun"],
            "planet": ["planet", "exoplanet"],
            "moon": ["moon", "lunar"],
            "asteroid": ["asteroid", "near-earth object"],
            "comet": ["comet"],
            "rocket engine": ["rocket engine", "combustion chamber", "engine cycle"],
            "launch vehicle": ["launch vehicle", "rocket anatomy", "launcher"],
            "spacecraft": ["spacecraft", "satellite", "probe", "lander", "rover"],
        }
        if any(alias in text for alias in aliases.get(requested_entity, [])):
            return 10.0
        return -12.0

    def search(
        self,
        question: str,
        limit: int = 7,
    ) -> list[dict[str, Any]]:
        normalized_question = self._normalize_question(question)
        query_tokens = self._tokens(normalized_question)
        requested_entity = self._detect_entity(normalized_question)
        ranked = [
            (
                self._score(query_tokens, document, normalized_question)
                + self._entity_compatibility_bonus(requested_entity, document),
                document,
            )
            for document in self._documents
        ]
        ranked.sort(key=lambda item: item[0], reverse=True)

        return [
            {
                **document,
                "score": round(score, 3),
            }
            for score, document in ranked[:limit]
            if score > 0
        ]

    def _sentences(self, text: str) -> list[str]:
        return [
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?])\s+", text)
            if sentence.strip()
        ]

    def _extract_answer_points(
        self,
        matches: list[dict[str, Any]],
        question: str,
    ) -> list[str]:
        query_tokens = set(self._tokens(question))
        candidates: list[tuple[float, str]] = []

        for match in matches[:5]:
            payload = match["payload"]

            fields = [
                payload.get("summary"),
                payload.get("deep_dive"),
                payload.get("analogy"),
                payload.get("real_example"),
                payload.get("importance"),
                payload.get("case_study"),
            ]

            for chapter in payload.get("chapters", []):
                fields.extend(chapter.get("paragraphs", []))
                fields.extend(chapter.get("key_points", []))
                fields.extend(chapter.get("case_examples", []))

            for field in fields:
                if not field:
                    continue
                for sentence in self._sentences(str(field)):
                    sentence_tokens = set(self._tokens(sentence))
                    overlap = len(query_tokens & sentence_tokens)
                    if not overlap and query_tokens:
                        continue
                    score = (
                        overlap * 3
                        + min(len(sentence_tokens), 30) / 30
                        + match["score"] / 20
                    )
                    candidates.append((score, sentence))

        candidates.sort(key=lambda item: item[0], reverse=True)

        selected: list[str] = []
        seen: set[str] = set()
        for _, sentence in candidates:
            normalized = re.sub(r"\W+", " ", sentence.lower()).strip()
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            selected.append(sentence)
            if len(selected) == 6:
                break

        return selected

    def _confidence(
        self,
        matches: list[dict[str, Any]],
    ) -> tuple[str, str]:
        if not matches:
            return (
                "low",
                "No close Sohogi knowledge match was found.",
            )

        first = matches[0]["score"]
        second = matches[1]["score"] if len(matches) > 1 else 0

        if first >= 18 or (first >= 12 and first - second >= 4):
            return (
                "high",
                "The question closely matches one or more Sohogi records.",
            )
        if first >= 6:
            return (
                "medium",
                "The answer is synthesized from related Sohogi topics.",
            )
        return (
            "low",
            "Only loosely related records were found; verify with the linked sources.",
        )

    def _local_answer(
        self,
        question: str,
        matches: list[dict[str, Any]],
    ) -> str:
        points = self._extract_answer_points(matches, question)

        requested_entity = self._detect_entity(question)
        if not points:
            return (
                "I do not yet have enough verified Sohogi knowledge to answer "
                "this question accurately. I have shown related resources below "
                "instead of guessing."
            )

        if requested_entity:
            compatible = [
                match for match in matches[:3]
                if self._entity_compatibility_bonus(
                    requested_entity,
                    match,
                ) > 0
            ]
            if not compatible:
                return (
                    "I found broadly related space material, but not a reliable "
                    f"answer about the requested {requested_entity}. "
                    "Sohogi will not substitute a different object type."
                )

        lead_title = matches[0]["title"]
        lead_type = matches[0]["entity_type"]

        opening = (
            f"The closest Sohogi match is **{lead_title}** "
            f"({lead_type}). Based on the available records:"
        )

        body = "\n".join(
            f"- {point}"
            for point in points
        )

        return f"{opening}\n\n{body}"

    def _ollama_answer(
        self,
        question: str,
        matches: list[dict[str, Any]],
    ) -> str | None:
        model = os.getenv("SOHOGI_OLLAMA_MODEL", "").strip()
        if not model:
            return None

        base_url = os.getenv(
            "SOHOGI_OLLAMA_URL",
            "http://127.0.0.1:11434",
        ).rstrip("/")

        context_parts = []
        for match in matches[:5]:
            payload = match["payload"]
            context_parts.append(
                "\n".join(
                    [
                        f"TITLE: {match['title']}",
                        f"TYPE: {match['entity_type']}",
                        f"CONTENT: {self._flatten(payload)[:5000]}",
                    ]
                )
            )

        prompt = f"""
You are the Sohogi Space Question Desk.

Answer the user's space question using only the supplied Sohogi context.
Use clear language, but preserve technical accuracy.
When evidence is incomplete, explicitly say what is uncertain.
Do not invent dates, specifications, organizations or missions.
Give a direct answer first, then a concise explanation.

QUESTION:
{question}

SOHOGI CONTEXT:
{chr(10).join(context_parts)}
""".strip()

        request = Request(
            f"{base_url}/api/generate",
            data=json.dumps(
                {
                    "model": model,
                    "prompt": prompt,
                    "stream": False,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(request, timeout=int(os.getenv("SOHOGI_OLLAMA_TIMEOUT_SECONDS", "75"))) as response:
                payload = json.loads(
                    response.read().decode("utf-8")
                )
                answer = str(payload.get("response", "")).strip()
                return answer or None
        except Exception:
            return None

    def _resource_links(
        self,
        question: str,
        matches: list[dict[str, Any]],
    ) -> dict[str, list[dict[str, str]]]:
        sohogi = []
        official = []
        seen_routes: set[str] = set()
        seen_official: set[str] = set()

        for match in matches[:7]:
            route = match.get("route", "")
            if route and route not in seen_routes:
                seen_routes.add(route)
                sohogi.append(
                    {
                        "title": match["title"],
                        "description": match["entity_type"].title(),
                        "url": route,
                    }
                )

            official_url = match.get("official_url", "")
            if (
                official_url.startswith(("http://", "https://"))
                and official_url not in seen_official
            ):
                seen_official.add(official_url)
                official.append(
                    {
                        "title": f"Official source: {match['title']}",
                        "description": match["entity_type"].title(),
                        "url": official_url,
                    }
                )

        encoded = quote_plus(question)
        official_focus = quote_plus(
            f"{question} NASA ESA ISRO JAXA"
        )

        research = [
            {
                "title": "Search arXiv research",
                "description": "Research papers and preprints",
                "url": (
                    "https://arxiv.org/search/"
                    f"?query={encoded}&searchtype=all"
                ),
            },
            {
                "title": "Search Google Scholar",
                "description": "Academic papers and citations",
                "url": (
                    "https://scholar.google.com/scholar"
                    f"?q={encoded}"
                ),
            },
        ]

        videos = [
            {
                "title": "Search YouTube",
                "description": "Videos related to this question",
                "url": (
                    "https://www.youtube.com/results"
                    f"?search_query={encoded}"
                ),
            },
            {
                "title": "Search official space channels",
                "description": "NASA, ESA, ISRO and JAXA-focused results",
                "url": (
                    "https://www.youtube.com/results"
                    f"?search_query={official_focus}"
                ),
            },
        ]

        return {
            "sohogi": sohogi,
            "official": official,
            "research": research,
            "videos": videos,
        }

    def answer(
        self,
        question: str,
        *,
        use_ai: bool = True,
    ) -> dict[str, Any]:
        clean_question = question.strip()

        if len(clean_question) < 3:
            raise ValueError(
                "Please enter a more complete space-related question."
            )

        normalized_question = self._normalize_question(
            clean_question
        )

        unsupported_markers = {
            "unknown hypothetical",
            "another universe",
            "imaginary planet",
            "fictional planet",
            "made-up planet",
        }

        if any(
            marker in normalized_question
            for marker in unsupported_markers
        ):
            return {
                "question": clean_question,
                "answer": (
                    "I do not have enough verified information to answer this "
                    "hypothetical question accurately. Sohogi will not infer a "
                    "specific factual property without defined scientific data."
                ),
                "answer_mode": "insufficient verified knowledge",
                "confidence": "low",
                "confidence_note": (
                    "The question refers to an undefined hypothetical object "
                    "that has no verifiable Sohogi record."
                ),
                "matched_records": [],
                "resources": self._resource_links(
                    clean_question,
                    [],
                ),
                "disclaimer": (
                    "Hypothetical scenarios can be explored when assumptions "
                    "such as mass, composition, temperature and orbit are supplied."
                ),
            }

        matches = self.search(clean_question)
        verified_fact = self._find_verified_fact(clean_question)
        if verified_fact:
            return self._verified_fact_response(
                clean_question,
                verified_fact,
                matches,
            )

        detected_intents = self._detect_intents(clean_question)
        if "counterfactual" in detected_intents:
            return {
                "question": clean_question,
                "answer": (
                    "I found related background material, but Sohogi does not "
                    "yet have a verified scenario covering the exact changed "
                    "parameter and assumptions in this what-if question. I will "
                    "not assemble unrelated sentences into a predicted outcome."
                ),
                "answer_mode": "unverified counterfactual blocked",
                "confidence": "low",
                "confidence_note": (
                    "Counterfactual questions require a curated scenario record "
                    "that states assumptions, immediate effects and secondary effects."
                ),
                "matched_records": [
                    {
                        "id": match["id"],
                        "title": match["title"],
                        "entity_type": match["entity_type"],
                        "score": match["score"],
                        "route": match["route"],
                    }
                    for match in matches[:5]
                ],
                "resources": self._resource_links(clean_question, matches),
                "disclaimer": (
                    "Provide or add a verified scenario before presenting a "
                    "scientific consequence as an answer."
                ),
            }

        confidence, confidence_note = self._confidence(matches)

        answer = None
        answer_mode = "local knowledge retrieval"

        if use_ai:
            answer = self._ollama_answer(clean_question, matches)
            if answer:
                answer_mode = "Ollama-enhanced Sohogi synthesis"

        if not answer:
            answer = self._local_answer(clean_question, matches)

        if answer_mode == "local knowledge retrieval" and confidence == "high":
            confidence = "medium"
            confidence_note = (
                "This is related-topic retrieval, not a verified direct-answer record."
            )

        if answer.startswith("I do not yet have enough verified"):
            confidence = "low"
            confidence_note = "No verified direct answer was available."

        return {
            "question": clean_question,
            "answer": answer,
            "answer_mode": answer_mode,
            "confidence": confidence,
            "confidence_note": confidence_note,
            "matched_records": [
                {
                    "id": match["id"],
                    "title": match["title"],
                    "entity_type": match["entity_type"],
                    "score": match["score"],
                    "route": match["route"],
                }
                for match in matches
            ],
            "resources": self._resource_links(
                clean_question,
                matches,
            ),
            "disclaimer": (
                "This is an educational response generated from Sohogi's "
                "current knowledge records. Verify critical technical, "
                "mission-planning or safety information using primary sources."
            ),
        }
