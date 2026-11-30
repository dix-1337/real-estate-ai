from __future__ import annotations

from os import getenv
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    db_host: str = "127.0.0.1"
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: str = "real_estate_dev"
    db_user: str = "real_estate_dev"
    db_password: SecretStr = SecretStr("real_estate_dev_only")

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
            }
        )
