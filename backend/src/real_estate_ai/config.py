from __future__ import annotations

from os import getenv
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @classmethod
    def from_environment(cls) -> Settings:
        return cls(log_level=getenv("REA_BACKEND_LOG_LEVEL", "INFO"))
