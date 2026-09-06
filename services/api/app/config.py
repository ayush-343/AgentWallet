"""
Configuration management and boot-time safety validation for AgentWallet API.
"""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application settings
    APP_NAME: str = "AgentWallet API"
    APP_ENV: Literal["development", "test", "staging", "production"] = "development"
    APP_SECRET_KEY: str = "replace-with-a-long-local-secret"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    NEXT_PUBLIC_API_BASE_URL: str = "http://localhost:8000/api/v1"

    # Database & Cache
    DATABASE_URL: str = "postgresql+psycopg://agentwallet:agentwallet@db:5432/agentwallet"
    REDIS_URL: str = "redis://redis:6379/0"

    # Razorpay (Test Mode Only in Hackathon MVP)
    NEXT_PUBLIC_RAZORPAY_KEY_ID: str = "rzp_test_replace_me"
    RAZORPAY_KEY_ID: str = "rzp_test_replace_me"
    RAZORPAY_KEY_SECRET: str = "replace_me"
    RAZORPAY_WEBHOOK_SECRET: str = "replace_me"
    FEATURE_RAZORPAY_ENABLED: bool = True

    # LLM Settings (Local Ollama / Deterministic / OpenAI)
    LLM_PROVIDER: Literal["deterministic", "ollama", "openai"] = "deterministic"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3:latest"
    OPENAI_API_KEY: str = ""

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @field_validator("NEXT_PUBLIC_API_BASE_URL", "NEXT_PUBLIC_RAZORPAY_KEY_ID")
    @classmethod
    def validate_no_secret_in_client_vars(cls, v: str) -> str:
        lowered = v.lower()
        if "secret" in lowered or "private" in lowered:
            raise ValueError(f"Client-facing variable contains forbidden keyword: {v}")
        return v

    @model_validator(mode="after")
    def validate_safety_rules(self) -> Settings:
        # Check Razorpay Key consistency
        if self.FEATURE_RAZORPAY_ENABLED:
            if self.APP_ENV != "production":
                if not self.RAZORPAY_KEY_ID.startswith("rzp_test_"):
                    msg = (
                        f"Non-production environment must use a Test Mode Razorpay Key starting "
                        f"with 'rzp_test_'. Received: {self.RAZORPAY_KEY_ID}"
                    )
                    raise ValueError(msg)
                if not self.NEXT_PUBLIC_RAZORPAY_KEY_ID.startswith("rzp_test_"):
                    msg = (
                        f"Non-production environment must use a Test Mode Razorpay Key for client "
                        f"starting with 'rzp_test_'. Received: {self.NEXT_PUBLIC_RAZORPAY_KEY_ID}"
                    )
                    raise ValueError(msg)

            if self.RAZORPAY_KEY_ID != self.NEXT_PUBLIC_RAZORPAY_KEY_ID:
                raise ValueError("RAZORPAY_KEY_ID and NEXT_PUBLIC_RAZORPAY_KEY_ID must match.")

        if self.LLM_PROVIDER == "openai" and not self.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is required when LLM_PROVIDER is set to 'openai'.")

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


# Secret redaction utility for structured logging
class SensitiveRedactor:
    """Utility to redact API keys, secrets, authorization headers, and signatures."""

    def __init__(self, secrets: list[str]) -> None:
        self.secrets = [s for s in secrets if s and len(s) > 4]

    def redact(self, text: str) -> str:
        redacted = text
        for secret in self.secrets:
            redacted = redacted.replace(secret, "[REDACTED]")
        # Redact generic bearer tokens / signature headers
        redacted = re.sub(
            r"(Bearer\s+)[A-Za-z0-9\-\._~\+\/]+=*",
            r"\1[REDACTED]",
            redacted,
            flags=re.IGNORECASE,
        )
        redacted = re.sub(
            r"(signature=)[A-Fa-f0-9]+",
            r"\1[REDACTED]",
            redacted,
            flags=re.IGNORECASE,
        )
        return redacted


def setup_logging(settings: Settings) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] [request_id=%(request_id)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
