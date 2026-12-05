"""Optional model reranking of a small hybrid candidate set."""

import json
import logging
from pathlib import Path
from time import perf_counter
from typing import Any

import httpx

from app.config import get_settings


logger = logging.getLogger(__name__)
PROMPT = Path(__file__).with_name("rerank.txt").read_text()
INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


async def rerank(question: str, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Use Gemini as a reranker; preserve hybrid order when the call fails."""

    settings = get_settings()
    if not settings.rag_llm_rerank or settings.gemini_api_key is None or len(candidates) < 2:
        return candidates
    if settings.tool_timeout_seconds <= (
        settings.rag_rerank_timeout_seconds * 2 + settings.rag_rerank_reserve_seconds
    ):
        logger.debug("rag llm_rerank_skipped=insufficient_timeout_budget")
        return candidates
    ids = [candidate["chunk_id"] for candidate in candidates]
    payload = {
        "model": settings.gemini_generation_model,
        "input": json.dumps({
            "question": question,
            "candidates": [{"id": item["chunk_id"], "text": item["text"][:1200]} for item in candidates],
        }, ensure_ascii=False),
        "system_instruction": PROMPT,
        "response_format": {
            "type": "text", "mime_type": "application/json",
            "schema": {
                "type": "object",
                "properties": {"ranking": {"type": "array", "items": {"type": "integer"}}},
                "required": ["ranking"],
            },
        },
        "generation_config": {"temperature": 0, "max_output_tokens": 160},
        "store": False,
    }
    for attempt in range(2):
        started = perf_counter()
        try:
            async with httpx.AsyncClient(timeout=settings.rag_rerank_timeout_seconds) as client:
                response = await client.post(
                    INTERACTIONS_URL,
                    headers={"x-goog-api-key": settings.gemini_api_key.get_secret_value()},
                    json=payload,
                )
                response.raise_for_status()
                interaction = response.json()
            output = "".join(
                part["text"] for step in interaction["steps"]
                if step.get("type") == "model_output"
                for part in step["content"] if part.get("type") == "text"
            )
            ranking = json.loads(output)["ranking"]
            if len(ranking) != len(ids) or set(ranking) != set(ids):
                raise ValueError("Reranker omitted or duplicated candidates")
            by_id = {candidate["chunk_id"]: candidate for candidate in candidates}
            logger.info(
                "rag reranker duration_seconds=%.3f outcome=success retried=%s",
                perf_counter() - started, attempt > 0,
            )
            logger.debug("rag llm_ranking=%s", ranking)
            return [by_id[chunk_id] for chunk_id in ranking]
        except Exception as error:
            status = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else None
            outcome = (
                "rate_limited" if status == 429 else
                "timeout" if isinstance(error, (httpx.TimeoutException, TimeoutError)) else
                "failed"
            )
            logger.warning(
                "rag reranker duration_seconds=%.3f outcome=%s retried=%s will_retry=%s error=%s status=%s",
                perf_counter() - started, outcome, attempt > 0, attempt == 0,
                type(error).__name__, status,
            )
    return candidates
