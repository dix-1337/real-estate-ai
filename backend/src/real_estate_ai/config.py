from __future__ import annotations

from os import getenv
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, SecretStr, model_validator

LOCAL_RATE_KEY = "local-development-rate-key-only"


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    db_host: str = "127.0.0.1"
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: str = "real_estate_dev"
    db_user: str = "real_estate_dev"
    db_password: SecretStr = SecretStr("real_estate_dev_only")
    s3_endpoint: HttpUrl = HttpUrl("http://127.0.0.1:8333")
    s3_access_key: SecretStr = Field(default=SecretStr("rea_dev"), min_length=1)
    s3_secret_key: SecretStr = Field(default=SecretStr("rea_dev_only"), min_length=1)
    identity_origin: str = "http://127.0.0.1:3000"
    identity_secure: bool = False
    identity_rate_key: SecretStr = SecretStr(LOCAL_RATE_KEY)
    security_marker_dir: Path = Path("/app/security-ledger/markers")
    smtp_host: str = "127.0.0.1"
    smtp_port: int = Field(default=1025, ge=1, le=65535)
    ai_mode: Literal["off", "demo", "real"] = "demo"
    llm_base_url: str = ""
    llm_model: str = ""
    llm_key: SecretStr = SecretStr("")
    ai_daily_tokens: int = Field(default=0, ge=0, le=1_000_000_000)

    @property
    def real_ai_configured(self) -> bool:
        try:
            url = urlsplit(self.llm_base_url)
            return bool(
                self.ai_mode == "real"
                and self.llm_key.get_secret_value().strip()
                and 0 < len(self.llm_model.strip()) <= 160
                and url.scheme == "https"
                and url.hostname
                and url.port != 0
                and not (url.username or url.password or url.query or url.fragment)
                and self.ai_daily_tokens > 0
            )
        except ValueError:
            return False

    @model_validator(mode="after")
    def validate_identity(self) -> Settings:
        origin = urlsplit(self.identity_origin)
        expected_scheme = "https" if self.identity_secure else "http"
        if (
            origin.scheme != expected_scheme
            or not origin.hostname
            or origin.username is not None
            or origin.path
            or self.identity_origin != f"{expected_scheme}://{origin.netloc}"
            or (
                not self.identity_secure
                and origin.hostname not in {"127.0.0.1", "localhost", "::1"}
            )
        ):
            raise ValueError("Invalid Identity origin")
        if origin.port == 0:
            raise ValueError("Invalid Identity port")
        rate_key = self.identity_rate_key.get_secret_value()
        if len(rate_key.encode()) < 24 or (self.identity_secure and rate_key == LOCAL_RATE_KEY):
            raise ValueError("Invalid Identity rate limit key")
        return self

    @classmethod
    def from_environment(cls) -> Settings:
        defaults = cls()
        return cls.model_validate(
            {
                "log_level": getenv("REA_BACKEND_LOG_LEVEL", defaults.log_level),
                "db_host": getenv("REA_DB_HOST", defaults.db_host),
                "db_port": getenv("REA_DB_PORT") or defaults.db_port,
                "db_name": getenv("REA_DB_NAME", defaults.db_name),
                "db_user": getenv("REA_DB_USER", defaults.db_user),
                "db_password": getenv("REA_DB_PASSWORD", defaults.db_password.get_secret_value()),
                "s3_endpoint": getenv("REA_S3_ENDPOINT")
                or f"http://127.0.0.1:{getenv('REA_S3_PORT') or '8333'}",
                "s3_access_key": getenv(
                    "REA_S3_ACCESS_KEY", defaults.s3_access_key.get_secret_value()
                ),
                "s3_secret_key": getenv(
                    "REA_S3_SECRET_KEY", defaults.s3_secret_key.get_secret_value()
                ),
                "identity_origin": getenv("REA_IDENTITY_ORIGIN")
                or f"http://127.0.0.1:{getenv('REA_FRONTEND_PORT') or '3000'}",
                "identity_secure": getenv("REA_IDENTITY_SECURE", "false"),
                "identity_rate_key": getenv("REA_IDENTITY_RATE_KEY", LOCAL_RATE_KEY),
                "security_marker_dir": getenv(
                    "REA_SECURITY_MARKER_DIR", defaults.security_marker_dir
                ),
                "smtp_host": getenv("REA_SMTP_HOST", defaults.smtp_host),
                "smtp_port": getenv("REA_SMTP_PORT") or defaults.smtp_port,
                "ai_mode": getenv("REA_AI_MODE") or defaults.ai_mode,
                "llm_base_url": getenv("REA_LLM_BASE_URL", ""),
                "llm_model": getenv("REA_LLM_MODEL", ""),
                "llm_key": getenv("REA_LLM_KEY", ""),
                "ai_daily_tokens": getenv("REA_AI_DAILY_TOKENS") or defaults.ai_daily_tokens,
            }
        )
