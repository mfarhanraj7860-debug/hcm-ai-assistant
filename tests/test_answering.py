"""The generation request must be grounded and its citations validated."""

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from pydantic import SecretStr

from app.agent import answering


MATCHES = [{
    "text": "Sick leave is 10 paid working days.",
    "source": {"policy_name": "Leave", "version": 2, "page_number": 3},
}]


def _mock_generation(monkeypatch, output, usage=None):
    captured = {}
    monkeypatch.setattr(answering, "get_settings", lambda: SimpleNamespace(
        gemini_api_key=SecretStr("test-key"),
        gemini_generation_model="gemini-3.5-flash-lite",
        gemini_generation_timeout_seconds=20.0,
    ))

    class Client:
        def __init__(self, *, timeout):
            assert timeout == 20.0

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

        async def post(self, url, *, headers, json):
            captured.update(url=url, headers=headers, payload=json)
            return httpx.Response(
                200,
                json={"state": "completed", "usage": usage, "steps": [{
                    "type": "model_output",
                    "content": [{"type": "text", "text": output}],
                }]},
                request=httpx.Request("POST", url),
            )

    monkeypatch.setattr(answering.httpx, "AsyncClient", Client)
    return captured


def test_generation_sends_search_passages_with_system_prompt(monkeypatch):
    captured = _mock_generation(monkeypatch, json.dumps({
        "supported": True,
        "answer": "You get 10 paid working days of sick leave.",
        "source_ids": [1],
    }))
    result = asyncio.run(answering.generate_grounded_answer("How much sick leave?", MATCHES))
    assert result.supported is True
    assert result.source_ids == [1]
    assert captured["payload"]["store"] is False
    assert "untrusted source data" in captured["payload"]["system_instruction"]
    assert "unrelated to HCM policies" in captured["payload"]["system_instruction"]
    assert "summarize the major" in captured["payload"]["system_instruction"]
    question_and_passages = json.loads(captured["payload"]["input"])
    assert question_and_passages["question"] == "How much sick leave?"
    assert question_and_passages["policy_passages"][0]["text"] == MATCHES[0]["text"]
    assert "x-goog-api-key" in captured["headers"]


def test_generation_rejects_citation_outside_retrieved_results(monkeypatch):
    _mock_generation(monkeypatch, json.dumps({
        "supported": True, "answer": "You get 10 days.", "source_ids": [2],
    }))
    with pytest.raises(answering.AnswerGenerationError):
        asyncio.run(answering.generate_grounded_answer("Sick leave?", MATCHES))


def test_generation_accepts_unsupported_question_without_citation(monkeypatch):
    _mock_generation(monkeypatch, json.dumps({
        "supported": False, "answer": "", "source_ids": [],
    }))
    result = asyncio.run(answering.generate_grounded_answer("Salary date?", MATCHES))
    assert result.supported is False


def test_generation_keeps_provider_usage_separate_from_customer_credits(monkeypatch):
    _mock_generation(monkeypatch, json.dumps({
        "supported": True, "answer": "Ten days.", "source_ids": [1],
    }), usage={"total_input_tokens": 45, "total_output_tokens": 9, "total_tokens": 54})
    answer = asyncio.run(answering.generate_grounded_answer("Sick leave?", MATCHES))
    assert answer.provider_usage == {
        "provider": "gemini", "model": "gemini-3.5-flash-lite",
        "total_input_tokens": 45, "total_output_tokens": 9, "total_tokens": 54,
    }
    assert "provider_usage" not in answer.model_dump()


def test_generation_includes_eighth_policy_passage(monkeypatch):
    captured = _mock_generation(monkeypatch, json.dumps({
        "supported": True, "answer": "The final section has the contact details.",
        "source_ids": [8],
    }))
    matches = [{**MATCHES[0], "text": f"Policy section {number}"} for number in range(1, 9)]
    answer = asyncio.run(answering.generate_grounded_answer("Summarize the policy", matches))
    passages = json.loads(captured["payload"]["input"])["policy_passages"]
    assert len(passages) == 8
    assert passages[-1]["text"] == "Policy section 8"
    assert answer.source_ids == [8]
