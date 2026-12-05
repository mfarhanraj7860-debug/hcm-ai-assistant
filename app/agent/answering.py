"""Generate short policy answers from verified search results."""

import json
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.config import get_settings


INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MAX_POLICY_PASSAGES = 8
SYSTEM_INSTRUCTION = Path(__file__).with_name("grounded_answer.txt").read_text()
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "supported": {"type": "boolean"},
        "answer": {"type": "string"},
        "source_ids": {"type": "array", "items": {"type": "integer"}},
    },
    "required": ["supported", "answer", "source_ids"],
}


class AnswerGenerationError(RuntimeError):
    """The model did not return a usable grounded answer."""


class GroundedAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    supported: bool
    answer: str = Field(max_length=1000)
    source_ids: list[int]
    provider_usage: dict[str, str | int] = Field(default_factory=dict, exclude=True)


async def generate_grounded_answer(question: str, matches: list[dict[str, Any]]) -> GroundedAnswer:
    """Ask Gemini to synthesize only the retrieved passages."""

    settings = get_settings()
    if settings.gemini_api_key is None:
        raise AnswerGenerationError("GEMINI_API_KEY is not configured")
    model = settings.gemini_generation_model.strip()
    if not model:
        raise AnswerGenerationError("GEMINI_GENERATION_MODEL is not configured")

    passages = [
        {
            "id": number,
            "policy_name": match["source"]["policy_name"],
            "policy_id": match["source"].get("policy_code") or match["source"].get("policy_id"),
            "section": match["source"].get("section"),
            "version": match["source"]["version"],
            "page_number": match["source"]["page_number"],
            "text": match["text"],
        }
        for number, match in enumerate(matches[:MAX_POLICY_PASSAGES], start=1)
    ]
    payload = {
        "model": model,
        "input": json.dumps(
            {"question": question, "policy_passages": passages}, ensure_ascii=False
        ),
        "system_instruction": SYSTEM_INSTRUCTION,
        "response_format": {
            "type": "text",
            "mime_type": "application/json",
            "schema": RESPONSE_SCHEMA,
        },
        "generation_config": {"max_output_tokens": 350, "temperature": 0.1},
        "store": False,
    }
    try:
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=settings.gemini_generation_timeout_seconds) as client:
                    response = await client.post(
                        INTERACTIONS_URL,
                        headers={"x-goog-api-key": settings.gemini_api_key.get_secret_value()},
                        json=payload,
                    )
                    response.raise_for_status()
                    interaction = response.json()
                break
            except httpx.HTTPError as error:
                if attempt or (
                    isinstance(error, httpx.HTTPStatusError)
                    and error.response.status_code == 429
                ):
                    raise
        if not isinstance(interaction, dict):
            raise ValueError("Gemini returned an invalid interaction")
        if interaction.get("state", interaction.get("status")) != "completed":
            raise ValueError("Gemini did not complete the answer")
        output = "".join(
            part["text"]
            for step in interaction["steps"]
            if step.get("type") == "model_output"
            for part in step["content"]
            if part.get("type") == "text"
        )
        answer = GroundedAnswer.model_validate_json(output)
    except (httpx.HTTPError, KeyError, TypeError, ValueError, ValidationError) as error:
        raise AnswerGenerationError("Gemini answer generation failed") from error

    usage = interaction.get("usage")
    metrics: dict[str, str | int] = {
        "provider": "gemini",
        "model": model,
    }
    if isinstance(usage, dict):
        for key in ("total_input_tokens", "total_output_tokens", "total_tokens"):
            value = usage.get(key)
            if type(value) is int and value >= 0:
                metrics[key] = value
    answer = answer.model_copy(update={"provider_usage": metrics})

    if answer.supported:
        if not answer.answer.strip() or not answer.source_ids:
            raise AnswerGenerationError("Gemini returned an uncited answer")
        if any(source_id not in range(1, len(passages) + 1) for source_id in answer.source_ids):
            raise AnswerGenerationError("Gemini cited an unknown passage")
    return answer
