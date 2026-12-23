from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from softwaretestpilot_shared.ai.types import AIProviderConfig

_ENV_NAMES = {
    "environment": "STP_ENVIRONMENT",
    "log_level": "STP_LOG_LEVEL",
    "database_url": "STP_DATABASE_URL",
    "temporal_address": "STP_TEMPORAL_ADDRESS",
    "temporal_namespace": "STP_TEMPORAL_NAMESPACE",
    "temporal_task_queue": "STP_TEMPORAL_TASK_QUEUE",
    "s3_endpoint_url": "STP_S3_ENDPOINT_URL",
    "s3_region": "STP_S3_REGION",
    "s3_access_key_id": "STP_S3_ACCESS_KEY_ID",
    "s3_secret_access_key": "STP_S3_SECRET_ACCESS_KEY",
    "s3_bucket": "STP_S3_BUCKET",
    "cors_origins": "STP_CORS_ORIGINS",
    "session_secret": "STP_SESSION_SECRET",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="STP_",
        case_sensitive=False,
        extra="ignore",
    )

    environment: Literal["development", "test", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    database_url: str = Field(min_length=1)
    temporal_address: str = "localhost:7233"
    temporal_namespace: str = "default"
    temporal_task_queue: str = "softwaretestpilot-platform"
    s3_endpoint_url: AnyHttpUrl | None = None
    s3_region: str = "us-east-1"
    s3_access_key_id: str | None = None
    s3_secret_access_key: SecretStr | None = None
    s3_bucket: str = "softwaretestpilot-artifacts"
    cors_origins: list[AnyHttpUrl] = [AnyHttpUrl("http://localhost:5173")]
    ai_provider: Literal["none", "openai"] = "none"
    openai_api_key: SecretStr | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: int = Field(default=120, ge=5, le=600)
    ai_max_retries: int = Field(default=2, ge=0, le=5)
    ai_usd_per_million_input_tokens: float = Field(default=0.15, ge=0)
    ai_usd_per_million_output_tokens: float = Field(default=0.60, ge=0)
    execution_runner_mode: Literal["docker", "subprocess"] = "docker"
    execution_docker_image: str = "softwaretestpilot/execution-runner:local"
    execution_timeout_seconds: int = Field(default=600, ge=30, le=3600)
    execution_memory_mb: int = Field(default=512, ge=128, le=8192)
    execution_cpu_limit: float = Field(default=1.0, ge=0.1, le=8.0)
    execution_network_allowlist: list[str] = Field(default_factory=list)

    def ai_provider_config(self) -> AIProviderConfig:
        key = self.openai_api_key.get_secret_value() if self.openai_api_key else None
        return AIProviderConfig(
            provider=self.ai_provider,
            openai_api_key=key,
            openai_base_url=self.openai_base_url,
            openai_model=self.openai_model,
            timeout_seconds=self.ai_timeout_seconds,
            max_retries=self.ai_max_retries,
            usd_per_million_input_tokens=self.ai_usd_per_million_input_tokens,
            usd_per_million_output_tokens=self.ai_usd_per_million_output_tokens,
        )


def format_validation_error(exc: ValidationError) -> str:
    details: list[str] = []
    for error in exc.errors():
        location = error.get("loc", ())
        field = str(location[0]) if location else "configuration"
        env_name = _ENV_NAMES.get(field, field)
        details.append(f"{env_name}: {error.get('msg', 'invalid value')}")
    joined = "; ".join(details) if details else str(exc)
    return (
        "SoftwareTestPilot configuration is invalid. "
        "Copy .env.example to .env and set the required variables. "
        f"{joined}"
    )


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        raise RuntimeError(format_validation_error(exc)) from exc
