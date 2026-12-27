"""
Signed dashboard sessions. The cookie is `user_id.expires.signature`, so nothing is stored.
"""

from __future__ import annotations

import hashlib
import hmac
import time
import uuid

from app.config import get_settings

SESSION_COOKIE = "agentwallet_session"
SESSION_SECONDS = 12 * 60 * 60


def _sign(message: str) -> str:
    secret = get_settings().APP_SECRET_KEY.encode()
    return hmac.new(secret, f"session:{message}".encode(), hashlib.sha256).hexdigest()


def create_session(user_id: uuid.UUID) -> str:
    message = f"{user_id}.{int(time.time()) + SESSION_SECONDS}"
    return f"{message}.{_sign(message)}"


def read_session(token: str | None) -> uuid.UUID | None:
    """The signed-in user, or None if the cookie is missing, forged or expired."""
    message, _, signature = (token or "").rpartition(".")
    if not message or not hmac.compare_digest(_sign(message).encode(), signature.encode()):
        return None
    user_id, _, expires = message.partition(".")
    return uuid.UUID(user_id) if int(expires) > time.time() else None


def password_matches(password: str) -> bool:
    return hmac.compare_digest(password.encode(), get_settings().OWNER_PASSWORD.encode())
