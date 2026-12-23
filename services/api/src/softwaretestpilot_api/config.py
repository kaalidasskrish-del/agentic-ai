"""API settings extending shared platform configuration."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, ValidationError
from pydantic_settings import SettingsConfigDict

from softwaretestpilot_shared.settings import Settings as PlatformSettings
from softwaretestpilot_shared.settings import format_validation_error


class ApiSettings(PlatformSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="STP_",
        case_sensitive=False,
        extra="ignore",
    )

    session_secret: SecretStr = Field(min_length=32)
    session_ttl_hours: int = Field(default=168, ge=1, le=24 * 30)
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    session_cookie_name: str = "stp_session"
    import_max_zip_bytes: int = Field(default=100 * 1024 * 1024, ge=1024)
    import_max_zip_entries: int = Field(default=10_000, ge=1)
    import_max_uncompressed_bytes: int = Field(default=500 * 1024 * 1024, ge=1024)
    github_api_base_url: str = "https://api.github.com"
    auth_rate_limit_per_minute: int = Field(default=120, ge=10, le=10_000)


@lru_cache
def get_settings() -> ApiSettings:
    try:
        return ApiSettings()
    except ValidationError as exc:
        raise RuntimeError(format_validation_error(exc)) from exc


Settings = ApiSettings

__all__ = ["ApiSettings", "Settings", "get_settings"]
