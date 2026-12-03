"""Deterministic local query processing, BM25, temporal gates and rank fusion."""

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from mage_med_contracts.retrieval import (
    RetrievalContribution,
    RetrievalMethod,
    RetrievalRequest,
    RetrievedEvidence,
    RetrievedRelationship,
    boundary,
)

STOP_WORDS = frozenset(
    "a an the and or of for to in on with about find show patient records".split()
)


def tokens(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return re.findall(r"[^\W_]+(?:[-.][^\W_]+)*", normalized)


def process_query(text: str) -> tuple[str, list[str]]:
    normalized = " ".join(unicodedata.normalize("NFKC", text).split())
    terms = list(dict.fromkeys(term for term in tokens(normalized) if term not in STOP_WORDS))
    if len(terms) > 64 or any(len(term) > 128 for term in terms):
        raise ValueError("query exceeds lexical token limits")
    return normalized, terms


def in_time_window(timestamp: datetime | date | None, request: RetrievalRequest) -> bool:
    if request.date_from is None and request.date_to is None:
        return True
    if timestamp is None:
        return request.include_unknown_time
    low = boundary(timestamp)
    high = boundary(timestamp, end=True)
    return not (
        (request.date_from is not None and high < boundary(request.date_from))
        or (request.date_to is not None and low > boundary(request.date_to, end=True))
    )


def lexical_scores(documents: dict[UUID, str], terms: list[str]) -> dict[UUID, float]:
    """BM25 with fixed k1=1.2/b=0.75; IDF derives only from the scoped eligible corpus."""
    if not documents or not terms:
        return {}
    counts = {key: Counter(tokens(text)) for key, text in documents.items()}
    lengths = {key: sum(count.values()) for key, count in counts.items()}
    average = sum(lengths.values()) / len(lengths) or 1
    frequencies = {term: sum(term in count for count in counts.values()) for term in terms}
    scores = {}
    for key, count in counts.items():
        score = 0.0
        for term in terms:
            frequency = count[term]
            if frequency:
                idf = math.log(
                    1 + (len(counts) - frequencies[term] + 0.5) / (frequencies[term] + 0.5)
                )
                score += (
                    idf
                    * frequency
                    * 2.2
                    / (frequency + 1.2 * (0.25 + 0.75 * lengths[key] / average))
                )
        if score > 0:
            scores[key] = score
    return scores


def rank_contribution(
    raw: float, upper: float, method: str, weight: float, rank: int, k: int
) -> tuple[float, float]:
    """Shared patient/reference score normalization and weighted RRF calculation."""
    normalized = (
        min(1.0, max(0.0, (raw + 1) / 2)) if method == "vector" else raw / upper if upper > 0 else 0
    )
    return normalized, weight / (k + rank)


@dataclass(frozen=True)
class RankedHit:
    evidence: RetrievedEvidence
    score: float
    relationships: tuple[RetrievedRelationship, ...] = ()


def ranked(hits: list[RankedHit], limit: int) -> list[RankedHit]:
    best: dict[UUID, RankedHit] = {}
    for hit in hits:
        key = hit.evidence.evidence_id
        previous = best.get(key)
        if previous is None:
            best[key] = hit
        else:
            relationships = {
                item.relationship_id: item for item in previous.relationships + hit.relationships
            }
            best[key] = RankedHit(
                previous.evidence,
                max(previous.score, hit.score),
                tuple(relationships[key] for key in sorted(relationships, key=str)),
            )
    return sorted(best.values(), key=lambda hit: (-hit.score, str(hit.evidence.evidence_id)))[
        :limit
    ]


def fuse(
    channels: dict[RetrievalMethod, list[RankedHit]], request: RetrievalRequest
) -> list[RetrievedEvidence]:
    """Weighted reciprocal rank fusion; native and normalized channel scores remain visible."""
    contributions: dict[UUID, list[RetrievalContribution]] = {}
    evidence: dict[UUID, RetrievedEvidence] = {}
    relationships: dict[UUID, dict[UUID, RetrievedRelationship]] = {}
    weights = request.weights.model_dump()
    # Fixed configured-channel denominator keeps scores comparable during degradation.
    active: list[RetrievalMethod] = (
        ["vector"]
        if request.mode == "vector_only"
        else ["graph"]
        if request.mode == "graph_only"
        else ["structured", "keyword", "vector", "graph"]
    )
    maximum = sum(weights[method] / (request.rrf_k + 1) for method in active)
    for method in active:
        hits = ranked(channels.get(method, []), 500)
        upper = max((hit.score for hit in hits), default=0)
        for rank, hit in enumerate(hits, start=1):
            key = hit.evidence.evidence_id
            evidence[key] = hit.evidence
            normalized, contribution = rank_contribution(
                hit.score, upper, method, weights[method], rank, request.rrf_k
            )
            contributions.setdefault(key, []).append(
                RetrievalContribution(
                    method=method,
                    rank=rank,
                    raw_score=hit.score,
                    normalized_score=normalized,
                    fusion_contribution=contribution,
                )
            )
            relationships.setdefault(key, {}).update(
                {item.relationship_id: item for item in hit.relationships}
            )
    results = []
    for key, item in evidence.items():
        parts = contributions[key]
        results.append(
            item.model_copy(
                update={
                    "retrieval_methods": [part.method for part in parts],
                    "retrieval_score": min(
                        1.0, sum(part.fusion_contribution for part in parts) / maximum
                    ),
                    "contributions": parts,
                    "graph_relationships": [
                        relationships[key][edge] for edge in sorted(relationships[key], key=str)
                    ],
                }
            )
        )
    return sorted(results, key=lambda item: (-item.retrieval_score, str(item.evidence_id)))[
        : request.limits.top_k
    ]
