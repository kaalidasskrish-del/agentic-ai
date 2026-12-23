from dataclasses import dataclass

from softwaretestpilot_shared.contracts import AgentRequest, AIProvider


@dataclass(frozen=True, slots=True)
class AgentTaskResult:
    """Bounded reasoning output returned to, but never persisted by, an agent."""

    content: str
    provider_request_id: str | None


class AgentRunner:
    def __init__(self, provider: AIProvider) -> None:
        self._provider = provider

    async def run(self, request: AgentRequest) -> AgentTaskResult:
        response = await self._provider.complete(request)
        return AgentTaskResult(
            content=response.content,
            provider_request_id=response.provider_request_id,
        )
