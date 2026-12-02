"""Focused checks for grounded chat responses."""

import asyncio

import pytest
import httpx
from fastapi import HTTPException
from pydantic import ValidationError

import app.api.chat as chat
import app.agent.answering as answering
import app.audit.middleware as audit_middleware
from app.auth import Identity, Role, get_current_user
from app.main import app
from app.tools.runner import ToolCreditError
from app.policies.query import search_terms
from app.policies.query import is_pdf_policy_count_question
from app.tools import search_policies as search_tool


USER = Identity(user_id="employee-a1", company_id="company-a", role=Role.EMPLOYEE)


@pytest.mark.parametrize(
    ("question", "terms"),
    [
        ("annual policy ke barey me btaao.", "annual"),
        ("annual leave kitne din milte hain?", "annual leave days"),
        ("salana chutti kitni hai?", "annual leave"),
        ("sick leave kitni hai?", "sick leave"),
        ("How much vacation time do I get?", "annual"),
        ("When can I take time off because I am unwell?", "illness"),
    ],
)
def test_policy_topic_words(question: str, terms: str) -> None:
    assert search_terms(question) == terms


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("How many policies in this pdf", True),
        ("How many annual leave days are in the PDF?", False),
        ("When will I receive my salary?", False),
    ],
)
def test_pdf_policy_count_intent(question: str, expected: bool) -> None:
    assert is_pdf_policy_count_question(question) is expected


def test_pdf_policy_count_uses_document_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    async def pdfs(user):
        assert user == USER
        return [{
            "policy_id": "policy-1",
            "policy_name": "Employee Leave Policy (Demo)",
            "version": 1,
            "file_name": "Employee_Leave_Policy.pdf",
            "section_count": 5,
        }]

    async def unexpected_search(*_args):
        raise AssertionError("Document count must not use passage search")

    monkeypatch.setattr(search_tool.policies, "active_pdf_policies", pdfs)
    monkeypatch.setattr(search_tool.policies, "search_policies", unexpected_search)
    result = asyncio.run(search_tool.run(
        USER,
        search_tool.SearchPoliciesInput(question="How many policies in this pdf"),
    ))

    assert "one active policy document" in result["answer"]
    assert "5 numbered sections" in result["answer"]
    assert result["sources"][0]["policy_name"] == "Employee Leave Policy (Demo)"


def test_chat_returns_pdf_count_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    async def count_result(*_args):
        return {
            "found": True,
            "answer": "Employee_Leave_Policy.pdf is registered as one active policy document.",
            "sources": [{
                "policy_name": "Employee Leave Policy (Demo)",
                "version": 1,
                "page_number": None,
            }],
            "results": [],
        }

    monkeypatch.setattr(chat, "run_tool", count_result)
    response = asyncio.run(chat.ask_policy_question(
        chat.ChatQuestion(question="How many policies in this pdf"), USER,
    ))

    assert "one active policy document" in response["answer"]
    assert response["sources"][0]["version"] == 1


def test_chat_uses_verified_identity_and_cites_policy(monkeypatch: pytest.MonkeyPatch) -> None:
    async def search(user, name, inputs):
        assert user == USER
        assert name == "search_policies"
        assert inputs == {"question": "What is my leave?", "top_k": 3}
        return {"found": True, "results": [{
            "text": "Employees receive 20 days of annual leave.",
            "source": {"policy_name": "Leave", "version": 2, "page_number": 3},
        }]}

    monkeypatch.setattr(chat, "run_tool", search)
    async def generate(question, matches):
        assert question == "What is my leave?"
        assert matches[0]["text"] == "Employees receive 20 days of annual leave."
        return answering.GroundedAnswer(
            supported=True, answer="You receive 20 days of annual leave.", source_ids=[1]
        )

    monkeypatch.setattr(chat, "generate_grounded_answer", generate)
    response = asyncio.run(chat.ask_policy_question(chat.ChatQuestion(question=" What is my leave? "), USER))
    assert response == {
        "answer": "You receive 20 days of annual leave.",
        "sources": [{"policy_name": "Leave", "version": 2, "page_number": 3}],
    }


def test_chat_does_not_invent_answer_when_no_source(monkeypatch: pytest.MonkeyPatch) -> None:
    async def search(*_):
        return {"found": False, "results": []}

    monkeypatch.setattr(chat, "run_tool", search)
    async def unexpected_generation(*_):
        raise AssertionError("No passage must skip the LLM")

    monkeypatch.setattr(chat, "generate_grounded_answer", unexpected_generation)
    response = asyncio.run(chat.ask_policy_question(chat.ChatQuestion(question="Unknown policy"), USER))
    assert response["sources"] == []
    assert "I don't know" in response["answer"]


def test_chat_passes_long_policy_to_generator_and_returns_short_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy_text = (
        "This fictional policy describes general employee support. " * 12
        + "\nSick leave 10 paid working days\n"
        + "Casual leave 7 paid working days\n"
        + "A medical certificate is required for sick leave exceeding 2 consecutive working days.\n"
        + "Unused sick and casual leave do not carry forward.\n"
        + "Managers handle unrelated administrative questions. " * 12
    )

    async def search(*_):
        return {"found": True, "results": [{
            "text": policy_text,
            "source": {"policy_name": "Employee Leave Policy (Demo)", "version": 2, "page_number": 1},
        }]}

    monkeypatch.setattr(chat, "run_tool", search)
    async def generate(question, matches):
        assert question == "Give me Sick leave policy."
        assert "A medical certificate is required" in matches[0]["text"]
        return answering.GroundedAnswer(
            supported=True,
            answer="Sick leave is 10 paid working days. A medical certificate is required after 2 consecutive working days. Unused sick leave does not carry forward.",
            source_ids=[1],
        )

    monkeypatch.setattr(chat, "generate_grounded_answer", generate)
    reply = asyncio.run(chat.ask_policy_question(
        chat.ChatQuestion(question="Give me Sick leave policy."), USER
    ))

    assert "10 paid working days" in reply["answer"]
    assert "A medical certificate is required" in reply["answer"]
    assert "does not carry forward" in reply["answer"]
    assert "Managers handle unrelated" not in reply["answer"]
    assert len(reply["answer"]) < 520
    assert reply["sources"][0]["page_number"] == 1


def test_chat_rejects_unrelated_retrieved_passage(monkeypatch: pytest.MonkeyPatch) -> None:
    async def search(*_):
        return {"found": True, "results": [{
            "text": "Annual leave is 20 days.",
            "source": {"policy_name": "Leave", "version": 1, "page_number": 1},
        }]}

    async def generate(_question, _matches):
        return answering.GroundedAnswer(supported=False, answer="", source_ids=[])

    monkeypatch.setattr(chat, "run_tool", search)
    monkeypatch.setattr(chat, "generate_grounded_answer", generate)
    reply = asyncio.run(chat.ask_policy_question(
        chat.ChatQuestion(question="When will I receive my salary?"), USER
    ))
    assert "I don't know" in reply["answer"]
    assert reply["sources"] == []


def test_chat_handles_credits_and_invalid_questions(monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_credits(*_):
        raise ToolCreditError("Not enough credits")

    monkeypatch.setattr(chat, "run_tool", no_credits)
    with pytest.raises(HTTPException) as error:
        asyncio.run(chat.ask_policy_question(chat.ChatQuestion(question="Leave"), USER))
    assert error.value.status_code == 409
    with pytest.raises(ValidationError):
        chat.ChatQuestion(question=" " * 3)
    with pytest.raises(ValidationError):
        chat.ChatQuestion(question="x" * 2001)


def test_chat_route_enforces_role_and_calls_search(monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_audit(**_):
        return None

    async def search(user, name, inputs):
        assert user == USER
        assert name == "search_policies"
        return {"found": False, "results": []}

    monkeypatch.setattr(audit_middleware, "log_event", no_audit)
    monkeypatch.setattr(chat, "run_tool", search)

    async def request_as(user):
        async def identity_override():
            return user

        app.dependency_overrides[get_current_user] = identity_override
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://app.test"
            ) as client:
                return await client.post("/chat/ask", json={"question": "Leave?"})
        finally:
            app.dependency_overrides.clear()

    allowed = asyncio.run(request_as(USER))
    assert allowed.status_code == 200
    assert allowed.json()["sources"] == []
    unknown_role = Identity.model_construct(
        user_id="other", company_id="company-a", role="unknown"
    )
    denied = asyncio.run(request_as(unknown_role))
    assert denied.status_code == 403
