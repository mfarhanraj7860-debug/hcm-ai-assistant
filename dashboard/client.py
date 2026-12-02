"""Server-side HTTP boundary between the dashboard and agent API."""

from typing import Any

import httpx
from fastapi import Request


class AgentUnavailable(RuntimeError):
    """Raised when the dashboard cannot reach the agent API."""


async def request_agent(
    request: Request,
    method: str,
    path: str,
    token: str,
    **kwargs: Any,
) -> httpx.Response:
    settings = request.app.state.dashboard_settings
    transport = getattr(request.app.state, "agent_transport", None)
    try:
        async with httpx.AsyncClient(
            base_url=str(settings.agent_api_url),
            timeout=settings.dashboard_request_timeout_seconds,
            transport=transport,
        ) as client:
            return await client.request(
                method,
                path,
                headers={"Authorization": f"Bearer {token}"},
                **kwargs,
            )
    except httpx.RequestError as error:
        raise AgentUnavailable("The agent API is unavailable") from error

