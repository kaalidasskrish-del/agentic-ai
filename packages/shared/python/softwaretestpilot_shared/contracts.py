from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True, slots=True)
class AgentRequest:
    task: str
    context: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class AgentResponse:
    content: str
    provider_request_id: str | None = None


class AIProvider(Protocol):
    async def complete(self, request: AgentRequest) -> AgentResponse:
        """Perform one bounded model request without mutating workflow state."""
        ...


class ArtifactStore(Protocol):
    async def put_file(self, key: str, source: Path, content_type: str) -> None: ...

    async def signed_download_url(self, key: str, expires_in_seconds: int = 900) -> str: ...


class IsolatedExecutor(Protocol):
    async def submit(self, source_artifact_key: str, execution_spec: Mapping[str, str]) -> str:
        """Submit untrusted work to an external isolated execution plane."""
        ...
