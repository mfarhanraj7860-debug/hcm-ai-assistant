"""Offline tests for the Gemini embedding boundary."""

import asyncio

import httpx
from pydantic import SecretStr
import pytest

from app.config import get_settings
import app.policies.embeddings as embeddings
from app.policies.embeddings import EmbeddingError


def run(coroutine):
    return asyncio.run(coroutine)


def vector() -> list[float]:
    return [1.0] + [0.0] * (
        get_settings().gemini_embedding_dimensions - 1
    )


@pytest.mark.parametrize(
    ("input_type", "expected_task_type"),
    [
        ("document", "RETRIEVAL_DOCUMENT"),
        ("question", "RETRIEVAL_QUERY"),
    ],
)
def test_gemini_uses_the_right_task_type(
    monkeypatch: pytest.MonkeyPatch,
    input_type: str,
    expected_task_type: str,
) -> None:
    seen_task_types: list[str] = []
    settings = get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr("test-key"))

    async def fake_request(texts, task_type, request_settings):
        del request_settings
        seen_task_types.append(task_type)
        return [vector() for _ in texts]

    monkeypatch.setattr(embeddings, "_request_gemini", fake_request)

    result = run(
        embeddings.embed_texts(
            ["synthetic test text"],
            input_type=input_type,
        )
    )

    assert result == [vector()]
    assert seen_task_types == [expected_task_type]


def test_fake_embedder_stays_offline() -> None:
    calls: list[list[str]] = []

    def fake_embedder(texts: list[str]) -> list[list[float]]:
        calls.append(texts)
        return [vector() for _ in texts]

    result = run(
        embeddings.embed_texts(
            ["synthetic local text"],
            input_type="document",
            embedder=fake_embedder,
        )
    )

    assert result == [vector()]
    assert calls == [["synthetic local text"]]


def test_gemini_retries_once(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr("test-key"))
    attempts = 0

    async def flaky_request(texts, task_type, request_settings):
        nonlocal attempts
        del task_type, request_settings
        attempts += 1
        if attempts == 1:
            raise httpx.ReadTimeout("test timeout")
        return [vector() for _ in texts]

    monkeypatch.setattr(embeddings, "_request_gemini", flaky_request)

    result = run(
        embeddings.embed_texts(
            ["synthetic retry text"],
            input_type="question",
        )
    )

    assert result == [vector()]
    assert attempts == 2


def test_gemini_fails_after_one_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr("test-key"))
    attempts = 0

    async def failed_request(texts, task_type, request_settings):
        nonlocal attempts
        del texts, task_type, request_settings
        attempts += 1
        raise httpx.ReadTimeout("test timeout")

    monkeypatch.setattr(embeddings, "_request_gemini", failed_request)

    with pytest.raises(EmbeddingError, match="failed after one retry"):
        run(
            embeddings.embed_texts(
                ["synthetic failure text"],
                input_type="question",
            )
        )

    assert attempts == 2


def test_empty_vectors_are_never_returned(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr("test-key"))
    attempts = 0

    async def empty_request(texts, task_type, request_settings):
        nonlocal attempts
        del texts, task_type, request_settings
        attempts += 1
        return [[]]

    monkeypatch.setattr(embeddings, "_request_gemini", empty_request)

    with pytest.raises(EmbeddingError, match="failed after one retry"):
        run(
            embeddings.embed_texts(
                ["synthetic empty-vector text"],
                input_type="document",
            )
        )

    assert attempts == 2


def test_pgvector_size_must_match_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        get_settings(),
        "gemini_embedding_dimensions",
        769,
    )

    with pytest.raises(EmbeddingError, match="vector size 768"):
        run(embeddings.ensure_embedding_column_size())
