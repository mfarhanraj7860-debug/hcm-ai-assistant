"""Grounded policy question endpoint for the dashboard chat."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.auth import Action, Identity, require
from app.agent.answering import AnswerGenerationError, generate_grounded_answer
from app.tools.runner import (
    ToolCallLimitError,
    ToolCreditError,
    ToolError,
    ToolTimeoutError,
    ToolUnavailableError,
    run_tool,
)


router = APIRouter()


class ChatQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


@router.post("/chat/ask")
async def ask_policy_question(
    body: ChatQuestion,
    user: Annotated[Identity, Depends(require(Action.ASK_POLICY_QUESTION))],
) -> dict:
    """Answer from active policies retrieved for the verified user's company."""

    try:
        result = await run_tool(
            user, "search_policies", {"question": body.question, "top_k": 3}
        )
    except ToolCreditError as error:
        raise HTTPException(status_code=409, detail="Not enough credits") from error
    except (ToolTimeoutError, ToolUnavailableError) as error:
        raise HTTPException(status_code=503, detail="Policy search is unavailable") from error
    except ToolCallLimitError as error:
        raise HTTPException(status_code=429, detail="Too many requests") from error
    except ToolError as error:
        raise HTTPException(status_code=503, detail="Policy search failed") from error

    if "answer" in result:
        return {"answer": result["answer"], "sources": result["sources"]}

    if not result["found"]:
        return {
            "answer": "I don't know. I couldn't verify an answer in the active policy documents. Please ask your policy owner.",
            "sources": [],
        }

    matches = result["results"][:3]
    try:
        generated = await generate_grounded_answer(body.question, matches)
    except AnswerGenerationError as error:
        raise HTTPException(status_code=503, detail="Policy answer generation is unavailable") from error

    if not generated.supported:
        return {
            "answer": "I don't know. I couldn't verify an answer in the active policy documents. Please ask your policy owner.",
            "sources": [],
        }

    sources = []
    seen = set()
    for source_id in generated.source_ids:
        source = matches[source_id - 1]["source"]
        citation = {
            "policy_name": source["policy_name"],
            "version": source["version"],
            "page_number": source["page_number"],
        }
        key = (citation["policy_name"], citation["version"], citation["page_number"])
        if key not in seen:
            sources.append(citation)
            seen.add(key)
    return {
        "answer": generated.answer.strip(),
        "sources": sources,
    }

