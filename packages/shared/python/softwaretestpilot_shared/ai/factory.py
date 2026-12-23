from __future__ import annotations

from softwaretestpilot_shared.ai.openai_provider import OpenAIStructuredProvider
from softwaretestpilot_shared.ai.types import (
    AIProviderConfig,
    ProviderNotConfiguredError,
    StructuredAIProvider,
)


def provider_status(config: AIProviderConfig) -> dict[str, str | bool]:
    configured = config.provider == "openai" and bool(config.openai_api_key)
    return {
        "provider": config.provider,
        "configured": configured,
        "model": config.openai_model if configured else "",
    }


def build_ai_provider(config: AIProviderConfig) -> StructuredAIProvider:
    if config.provider == "none" or not config.openai_api_key:
        raise ProviderNotConfiguredError(
            "No AI provider is configured. Set STP_AI_PROVIDER=openai and STP_OPENAI_API_KEY."
        )
    if config.provider == "openai":
        return OpenAIStructuredProvider(
            api_key=config.openai_api_key,
            model=config.openai_model,
            base_url=config.openai_base_url,
            usd_per_million_input=config.usd_per_million_input_tokens,
            usd_per_million_output=config.usd_per_million_output_tokens,
        )
    raise ProviderNotConfiguredError(f"Unsupported AI provider: {config.provider}")
