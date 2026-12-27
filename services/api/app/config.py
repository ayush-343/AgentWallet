"""
Configuration management and boot-time safety validation for AgentWallet API.
"""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Published in the README, so the demo login screen can show it.
DEMO_PASSWORD = "agentwallet-demo"


def is_placeholder(secret: str) -> bool:
    """True for the values in this file and .env.example, which anyone can read."""
    return secret.lower().startswith(("replace", "your_"))


# The repo-root .env is shared with Docker; one in the working directory overrides it.
ENV_FILES = (Path(__file__).resolve().parents[3] / ".env", Path(".env"))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application settings
    APP_NAME: str = "AgentWallet API"
    APP_ENV: Literal["development", "test", "staging", "production"] = "development"
    # Signs dashboard sessions.
    APP_SECRET_KEY: str = "replace_with_a_long_random_secret"
    # Signs audit records. Changing it makes every existing record fail verification.
    AUDIT_SECRET_KEY: str = "replace_with_a_different_long_random_secret"
    # The dashboard has one owner, who signs in with this password.
    OWNER_PASSWORD: str = DEMO_PASSWORD
    # Loads the demo wallet and allows "Reset demo", which deletes everything.
    DEMO_MODE: bool = True
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    NEXT_PUBLIC_API_BASE_URL: str = "http://localhost:8000/api/v1"

    # Daily limits and envelope periods follow the calendar here, whatever the server's clock says.
    BUDGET_TIMEZONE: str = "Asia/Kolkata"

    # Database (SQLite needs no setup; Docker Compose switches this to PostgreSQL)
    DATABASE_URL: str = "sqlite+aiosqlite:///agentwallet.db"

    # Razorpay (Test Mode Only in Hackathon MVP)
    NEXT_PUBLIC_RAZORPAY_KEY_ID: str = "rzp_test_mock_local"
    RAZORPAY_KEY_ID: str = "rzp_test_mock_local"
    RAZORPAY_KEY_SECRET: str = "replace_me"
    RAZORPAY_WEBHOOK_SECRET: str = "replace_me"
    FEATURE_RAZORPAY_ENABLED: bool = True

    # LLM settings
    LLM_PROVIDER: Literal["deterministic", "ollama", "claude"] = "ollama"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen3.5:4b"
    ANTHROPIC_API_KEY: str = ""
    CLAUDE_MODEL: str = "claude-opus-5-6"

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
    def validate_no_published_secrets_in_production(self) -> Settings:
        if self.APP_ENV == "production":
            for name in ("APP_SECRET_KEY", "AUDIT_SECRET_KEY"):
                if is_placeholder(getattr(self, name)):
                    raise ValueError(f"Set {name} to a private random value in production.")
            if self.OWNER_PASSWORD == DEMO_PASSWORD and not self.DEMO_MODE:
                raise ValueError("Set OWNER_PASSWORD to a private password in production.")
        return self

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


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
