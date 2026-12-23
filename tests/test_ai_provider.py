import json
from unittest.mock import patch

import httpx
import pytest

from softwaretestpilot_shared.ai.factory import build_ai_provider, provider_status
from softwaretestpilot_shared.ai.openai_provider import OpenAIStructuredProvider
from softwaretestpilot_shared.ai.types import (
    AIProviderConfig,
    AIProviderError,
    ProviderNotConfiguredError,
    StructuredCompletionRequest,
)


def test_provider_status_unconfigured() -> None:
    status = provider_status(AIProviderConfig(provider="none"))
    assert status["configured"] is False
    assert status["provider"] == "none"


def test_provider_status_openai_without_key() -> None:
    status = provider_status(AIProviderConfig(provider="openai", openai_api_key=None))
    assert status["configured"] is False


def test_build_provider_requires_configuration() -> None:
    with pytest.raises(ProviderNotConfiguredError):
        build_ai_provider(AIProviderConfig(provider="none"))


def test_build_openai_provider() -> None:
    provider = build_ai_provider(AIProviderConfig(provider="openai", openai_api_key="test-key"))
    assert isinstance(provider, OpenAIStructuredProvider)


class _MockHttpxClient:
    def __init__(self, handler):
        self._handler = handler

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    async def post(self, url: str, **kwargs):
        request = httpx.Request("POST", f"https://api.openai.com/v1{url}", **kwargs)
        response = self._handler(request)
        if hasattr(response, "__await__"):
            response = await response
        return response


@pytest.mark.asyncio
async def test_openai_provider_parses_json_and_records_usage() -> None:
    provider = OpenAIStructuredProvider(
        api_key="test-key",
        model="gpt-4o-mini",
        base_url="https://api.openai.com/v1",
        usd_per_million_input=0.15,
        usd_per_million_output=0.6,
    )
    payload = {
        "requirements": [
            {
                "stable_id": "REQ-001",
                "category": "functional",
                "description": "System shall respond to health checks.",
                "priority": "high",
                "source_reference": "src/main.py",
                "confidence": "extracted",
                "acceptance_criteria": ["GET /health returns 200"],
                "dependencies": [],
                "ambiguities": [],
                "validation_status": "draft",
            }
        ],
        "analysis_notes": "ok",
        "incomplete_areas": [],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("X-Request-ID") == "corr-1"
        assert "Bearer test-key" in request.headers.get("Authorization", "")
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "choices": [{"message": {"content": json.dumps(payload)}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50},
            },
        )

    request = StructuredCompletionRequest(
        system_prompt="sys",
        user_prompt="user",
        json_schema_hint="{}",
        correlation_id="corr-1",
        timeout_seconds=5,
        max_retries=0,
    )
    with patch(
        "softwaretestpilot_shared.ai.openai_provider.httpx.AsyncClient",
        side_effect=lambda **_kwargs: _MockHttpxClient(handler),
    ):
        result = await provider.complete_json(request)

    assert result.parsed_json == payload
    assert result.usage is not None
    assert result.usage.prompt_tokens == 100
    assert result.estimated_cost_usd is not None


@pytest.mark.asyncio
async def test_openai_provider_rate_limit_retryable() -> None:
    provider = OpenAIStructuredProvider(
        api_key="test-key",
        model="gpt-4o-mini",
        base_url="https://api.openai.com/v1",
        usd_per_million_input=0.15,
        usd_per_million_output=0.6,
    )

    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "rate limit"}})

    request = StructuredCompletionRequest(
        system_prompt="sys",
        user_prompt="user",
        json_schema_hint="{}",
        correlation_id="corr-2",
        timeout_seconds=5,
        max_retries=0,
    )
    with (
        patch(
            "softwaretestpilot_shared.ai.openai_provider.httpx.AsyncClient",
            side_effect=lambda **_kwargs: _MockHttpxClient(handler),
        ),
        pytest.raises(AIProviderError) as exc,
    ):
        await provider.complete_json(request)
    assert exc.value.code == "ai_rate_limited"
    assert exc.value.retryable is True


@pytest.mark.asyncio
async def test_openai_provider_invalid_json_not_retryable() -> None:
    provider = OpenAIStructuredProvider(
        api_key="test-key",
        model="gpt-4o-mini",
        base_url="https://api.openai.com/v1",
        usd_per_million_input=0.15,
        usd_per_million_output=0.6,
    )

    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "not-json"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            },
        )

    request = StructuredCompletionRequest(
        system_prompt="sys",
        user_prompt="user",
        json_schema_hint="{}",
        correlation_id="corr-3",
        timeout_seconds=5,
        max_retries=0,
    )
    with (
        patch(
            "softwaretestpilot_shared.ai.openai_provider.httpx.AsyncClient",
            side_effect=lambda **_kwargs: _MockHttpxClient(handler),
        ),
        pytest.raises(AIProviderError) as exc,
    ):
        await provider.complete_json(request)
    assert exc.value.code == "ai_invalid_json"
    assert exc.value.retryable is False
