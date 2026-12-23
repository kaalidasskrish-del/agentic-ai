from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import httpx

from softwaretestpilot_shared.ai.types import (
    AIProviderError,
    CompletionResult,
    StructuredCompletionRequest,
    TokenUsage,
)

logger = logging.getLogger(__name__)


class OpenAIStructuredProvider:
    provider_name = "openai"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str,
        usd_per_million_input: float,
        usd_per_million_output: float,
    ) -> None:
        self.model = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._usd_in = usd_per_million_input
        self._usd_out = usd_per_million_output

    async def complete_json(self, request: StructuredCompletionRequest) -> CompletionResult:
        last_error: Exception | None = None
        attempts = request.max_retries + 1
        for attempt in range(attempts):
            try:
                return await self._complete_once(request)
            except AIProviderError as exc:
                last_error = exc
                if not exc.retryable or attempt >= attempts - 1:
                    raise
                await asyncio.sleep(min(2**attempt, 8))
            except httpx.TimeoutException as exc:
                last_error = exc
                if attempt >= attempts - 1:
                    raise AIProviderError(
                        "ai_timeout",
                        "AI provider request timed out.",
                        retryable=True,
                    ) from exc
                await asyncio.sleep(min(2**attempt, 8))
        raise AIProviderError("ai_failed", str(last_error or "unknown"), retryable=False)

    async def _complete_once(self, request: StructuredCompletionRequest) -> CompletionResult:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {
                    "role": "user",
                    "content": (
                        f"{request.user_prompt}\n\n"
                        f"Respond with a single JSON object matching this schema:\n"
                        f"{request.json_schema_hint}"
                    ),
                },
            ],
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "X-Request-ID": request.correlation_id,
        }
        async with httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(request.timeout_seconds),
        ) as client:
            response = await client.post("/chat/completions", json=payload, headers=headers)

        if response.status_code == 429:
            raise AIProviderError(
                "ai_rate_limited",
                "AI provider rate limit reached.",
                retryable=True,
                status_code=429,
            )
        if response.status_code >= 500:
            raise AIProviderError(
                "ai_provider_unavailable",
                "AI provider returned a server error.",
                retryable=True,
                status_code=response.status_code,
            )
        if response.status_code != 200:
            raise AIProviderError(
                "ai_provider_error",
                "AI provider rejected the request.",
                retryable=False,
                status_code=response.status_code,
            )

        body = response.json()
        request_id = response.headers.get("x-request-id") or body.get("id")
        choices = body.get("choices") or []
        if not choices:
            raise AIProviderError("ai_empty_response", "AI provider returned no choices.")
        content = str(choices[0].get("message", {}).get("content", ""))
        parsed: dict[str, Any] | None
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            raise AIProviderError(
                "ai_invalid_json",
                "AI provider returned non-JSON content.",
                retryable=False,
            ) from exc

        usage_raw = body.get("usage") or {}
        usage = TokenUsage(
            prompt_tokens=int(usage_raw.get("prompt_tokens", 0)),
            completion_tokens=int(usage_raw.get("completion_tokens", 0)),
            total_tokens=int(usage_raw.get("total_tokens", 0)),
        )
        cost = (
            usage.prompt_tokens / 1_000_000 * self._usd_in
            + usage.completion_tokens / 1_000_000 * self._usd_out
        )
        logger.info(
            "ai_completion",
            extra={
                "correlation_id": request.correlation_id,
                "provider": self.provider_name,
                "model": self.model,
                "prompt_tokens": usage.prompt_tokens,
                "completion_tokens": usage.completion_tokens,
            },
        )
        return CompletionResult(
            content=content,
            parsed_json=parsed,
            provider_name=self.provider_name,
            model=self.model,
            provider_request_id=str(request_id) if request_id else None,
            usage=usage,
            estimated_cost_usd=round(cost, 6),
        )
