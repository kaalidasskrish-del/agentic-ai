from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field


class AIProviderError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.status_code = status_code


class ProviderNotConfiguredError(AIProviderError):
    def __init__(self, message: str) -> None:
        super().__init__(
            "ai_provider_not_configured",
            message,
            retryable=False,
        )


@dataclass(frozen=True, slots=True)
class TokenUsage:
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


@dataclass(frozen=True, slots=True)
class CompletionResult:
    content: str
    parsed_json: dict[str, Any] | None
    provider_name: str
    model: str
    provider_request_id: str | None
    usage: TokenUsage | None
    estimated_cost_usd: float | None


@dataclass(frozen=True, slots=True)
class StructuredCompletionRequest:
    system_prompt: str
    user_prompt: str
    json_schema_hint: str
    correlation_id: str
    timeout_seconds: int
    max_retries: int


class StructuredAIProvider(Protocol):
    provider_name: str
    model: str

    async def complete_json(self, request: StructuredCompletionRequest) -> CompletionResult:
        """Return JSON text and optional parsed object."""
        ...


class AIProviderConfig(BaseModel):
    provider: Literal["none", "openai"] = "none"
    openai_api_key: str | None = Field(default=None, repr=False)
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    timeout_seconds: int = Field(default=120, ge=5, le=600)
    max_retries: int = Field(default=2, ge=0, le=5)
    usd_per_million_input_tokens: float = Field(default=0.15, ge=0)
    usd_per_million_output_tokens: float = Field(default=0.60, ge=0)
