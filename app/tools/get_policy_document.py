"""Tool: Get an original policy document."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app import policies
from app.auth import Identity


PRICE_LEVEL = "Standard"


class GetPolicyDocumentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_id: UUID


def validate_inputs(inputs: dict[str, Any]) -> GetPolicyDocumentInput:
    return GetPolicyDocumentInput.model_validate(inputs)


async def run(
    user: Identity,
    inputs: GetPolicyDocumentInput,
) -> dict[str, Any]:
    document = await policies.get_policy_document(user, str(inputs.policy_id))
    return {
        "file_name": document["file_name"],
        "file_type": document["file_type"],
        "content": document["content"],
        "source": {
            "policy_id": document["id"],
            "policy_name": document["name"],
            "version": document["version"],
            "page_number": None,
        },
    }
