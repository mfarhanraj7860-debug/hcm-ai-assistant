"""Small BM25 and reciprocal rank fusion for retrieved policy candidates."""

from collections import Counter
import json
import math
from pathlib import Path
import re
from typing import Any

from app.config import get_settings
from app.policies.query import search_terms


TOPIC_HINTS: dict[str, list[str]] = json.loads(Path(__file__).with_name("topic_hints.json").read_text())


def fuse_candidates(queries: list[str], candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rerank vector/keyword candidates using BM25 lexical evidence."""

    if not candidates:
        return candidates
    settings = get_settings()
    terms = set(search_terms(" ".join(queries)).split())
    documents = [
        Counter(re.findall(r"\w+", (item["text"] + " " + item["policy_name"]).casefold()))
        for item in candidates
    ]
    average_length = sum(sum(doc.values()) for doc in documents) / len(documents)
    document_frequency = Counter(term for doc in documents for term in terms if doc[term])
    bm25_scores = {}
    for item, doc in zip(candidates, documents):
        length_factor = 1 - settings.rag_bm25_b + settings.rag_bm25_b * sum(doc.values()) / max(average_length, 1)
        score = 0.0
        for term in terms:
            frequency = doc[term]
            if frequency:
                idf = math.log(1 + (len(documents) - document_frequency[term] + 0.5) / (document_frequency[term] + 0.5))
                score += idf * frequency * (settings.rag_bm25_k1 + 1) / (
                    frequency + settings.rag_bm25_k1 * length_factor
                )
        bm25_scores[item["chunk_id"]] = score
    vector_order = sorted(candidates, key=lambda item: float(item["similarity"]), reverse=True)
    lexical_order = sorted(candidates, key=lambda item: bm25_scores[item["chunk_id"]], reverse=True)
    vector_ranks = {item["chunk_id"]: rank for rank, item in enumerate(vector_order, 1)}
    lexical_ranks = {item["chunk_id"]: rank for rank, item in enumerate(lexical_order, 1)}
    question_terms = set(search_terms(queries[0]).split())
    topic_scores = {
        code: len(question_terms.intersection(hints)) for code, hints in TOPIC_HINTS.items()
    }
    maximum_topic_score = max(topic_scores.values())
    preferred_codes = {
        code for code, score in topic_scores.items() if score == maximum_topic_score and score > 0
    }
    for item in candidates:
        chunk_id = item["chunk_id"]
        score = 1 / (settings.rag_rrf_k + vector_ranks[chunk_id])
        if bm25_scores[chunk_id] > 0:
            score += 1 / (settings.rag_rrf_k + lexical_ranks[chunk_id])
        if len(preferred_codes) == 1 and item.get("policy_code") in preferred_codes:
            score += settings.rag_topic_boost
        item["rerank_score"] = score
    return sorted(candidates, key=lambda item: item["rerank_score"], reverse=True)
