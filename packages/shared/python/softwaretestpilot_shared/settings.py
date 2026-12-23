from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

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
