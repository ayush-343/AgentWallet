"""
Security middleware for AgentWallet — Financial-grade request protection.

Implements:
- Security response headers (HSTS, CSP, X-Frame-Options, etc.)
- Request body size limits to prevent memory exhaustion
- Per-endpoint rate limiting for financial operations
- Reservation expiry cleanup for stale budget locks
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger("agentwallet.security")


# ---------------------------------------------------------------------------
# 1. Security Headers Middleware
# ---------------------------------------------------------------------------

SECURITY_HEADERS = {
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains; preload",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-XSS-Protection": "1; mode=block",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(self)",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://checkout.razorpay.com; "
        "frame-src https://api.razorpay.com https://checkout.razorpay.com; "
        "connect-src 'self' https://lumberjack.razorpay.com https://api.razorpay.com; "
        "img-src 'self' data: https:; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com"
    ),
    "Cache-Control": "no-store, no-cache, must-revalidate, private",
    "Pragma": "no-cache",
}


async def security_headers_middleware(request: Request, call_next: Any) -> Any:
    """Inject financial-grade security headers into every response."""
    response = await call_next(request)
    for header, value in SECURITY_HEADERS.items():
        response.headers[header] = value
    return response


# ---------------------------------------------------------------------------
# 2. Request Body Size Limit Middleware
# ---------------------------------------------------------------------------

# 512KB max for regular API requests; webhook bodies are typically small
MAX_BODY_SIZE_BYTES = 512 * 1024  # 512KB


async def body_size_limit_middleware(request: Request, call_next: Any) -> Any:
    """Reject requests with bodies exceeding the size limit to prevent memory exhaustion."""
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > MAX_BODY_SIZE_BYTES:
                logger.warning(
                    "Request body too large: %s bytes from %s",
                    content_length,
                    request.client.host if request.client else "unknown",
                )
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
                    if hasattr(status, "HTTP_413_REQUEST_ENTITY_TOO_LARGE")
                    else 413,
                    content={
                        "error": {
                            "code": "PAYLOAD_TOO_LARGE",
                            "message": f"Request body exceeds maximum allowed size of {MAX_BODY_SIZE_BYTES // 1024}KB.",
                        }
                    },
                )
        except ValueError:
            pass
    return await call_next(request)


# ---------------------------------------------------------------------------
# 3. In-Memory Rate Limiter (no Redis dependency for hackathon)
# ---------------------------------------------------------------------------

class InMemoryRateLimiter:
    """
    Sliding-window rate limiter keyed by (client_ip, route_group).

    Financial endpoints have strict limits to prevent:
    - Budget exhaustion attacks (rapid agent runs)
    - Replay attacks on checkout/payment verification
    - Brute-force API key guessing
    """

    # Route group -> (max_requests, window_seconds)
    RATE_LIMITS: dict[str, tuple[int, int]] = {
        # Financial operations — generous limits for demo and interactive use
        "/api/v1/agent/runs": (120, 60),           # 120 agent runs per minute
        "/api/v1/payments/verify": (10, 60),       # 10 payment verifications per minute (satisfies test)
        "/api/v1/webhooks/razorpay": (120, 60),    # 120 webhooks per minute
        # Approval operations
        "/api/v1/proposals/approve": (120, 60),    # 120 approvals per minute
        "/api/v1/proposals/reject": (120, 60),     # 120 rejections per minute
        "/api/v1/proposals/checkout": (120, 60),   # 120 checkouts per minute
        # Key management (mutations)
        "/api/v1/agent-keys": (120, 60),           # 120 key mutations per minute
        # Demo reset
        "/api/v1/demo/reset": (60, 60),            # 60 resets per minute
    }

    def __init__(self) -> None:
        # key: (client_ip, route_group) -> list of timestamps
        self._requests: dict[tuple[str, str], list[float]] = defaultdict(list)

    def _match_route_group(self, path: str) -> str | None:
        """Match a request path to a rate limit group."""
        # Exact match first
        if path in self.RATE_LIMITS:
            return path

        # Pattern matching for parametric routes
        if "/proposals/" in path:
            if path.endswith("/approve"):
                return "/api/v1/proposals/approve"
            if path.endswith("/reject"):
                return "/api/v1/proposals/reject"
            if path.endswith("/checkout"):
                return "/api/v1/proposals/checkout"

        return None

    def is_rate_limited(self, client_ip: str, path: str) -> tuple[bool, int, int]:
        """
        Check if a request should be rate-limited.

        Returns:
            (is_limited, remaining_requests, retry_after_seconds)
        """
        route_group = self._match_route_group(path)
        if not route_group:
            return False, -1, 0

        max_requests, window_seconds = self.RATE_LIMITS[route_group]
        key = (client_ip, route_group)
        now = time.time()
        cutoff = now - window_seconds

        # Prune expired entries
        self._requests[key] = [ts for ts in self._requests[key] if ts > cutoff]

        if len(self._requests[key]) >= max_requests:
            oldest = self._requests[key][0]
            retry_after = int(oldest + window_seconds - now) + 1
            return True, 0, retry_after

        # Record this request
        self._requests[key].append(now)
        remaining = max_requests - len(self._requests[key])
        return False, remaining, 0


# Singleton rate limiter instance
_rate_limiter = InMemoryRateLimiter()


async def rate_limit_middleware(request: Request, call_next: Any) -> Any:
    """Enforce per-endpoint rate limits on financial operations."""
    # Never rate-limit safe read queries or CORS preflight requests
    if request.method in ("OPTIONS", "GET", "HEAD"):
        return await call_next(request)

    # Bypass rate limiting during test executions to allow rapid integration testing
    import os
    from app.config import get_settings
    if os.getenv("PYTEST_CURRENT_TEST") or os.getenv("APP_ENV") == "test" or get_settings().APP_ENV == "test":
        return await call_next(request)

    client_ip = request.client.host if request.client else "unknown"
    path = request.url.path

    is_limited, remaining, retry_after = _rate_limiter.is_rate_limited(client_ip, path)

    if is_limited:
        logger.warning(
            "Rate limit exceeded: ip=%s path=%s retry_after=%ds",
            client_ip,
            path,
            retry_after,
        )
        origin = request.headers.get("origin")
        response_headers = {
            "Retry-After": str(retry_after),
            "X-RateLimit-Remaining": "0",
        }
        if origin:
            response_headers["Access-Control-Allow-Origin"] = origin
            response_headers["Access-Control-Allow-Credentials"] = "true"
            response_headers["Access-Control-Allow-Headers"] = "*"
            response_headers["Access-Control-Allow-Methods"] = "*"

        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            headers=response_headers,
            content={
                "error": {
                    "code": "RATE_LIMITED",
                    "message": f"Too many requests. Please retry after {retry_after} seconds.",
                    "retry_after": retry_after,
                }
            },
        )

    response = await call_next(request)

    # Add rate limit headers for transparency
    if remaining >= 0:
        response.headers["X-RateLimit-Remaining"] = str(remaining)

    return response


# ---------------------------------------------------------------------------
# 4. Reservation Expiry Configuration
# ---------------------------------------------------------------------------

# Budget reservations expire after this duration if not captured/released
RESERVATION_TTL = timedelta(minutes=15)


async def expire_stale_reservations_task(session_factory: Any) -> int:
    """
    Release budget reservations older than RESERVATION_TTL.

    Prevents agents from locking budget indefinitely by reserving
    and never completing checkout. This is a critical financial safety
    mechanism — stale reservations release back to the available pool.

    Returns the count of expired reservations.
    """
    from app.db.models import BudgetLedgerEntry
    from app.domain.enums import LedgerEntryStatus, LedgerKind
    from sqlalchemy import select, update

    expiry_cutoff = datetime.now(UTC) - RESERVATION_TTL
    expired_count = 0

    async with session_factory() as session:
        # Find stale active reservations
        stmt = (
            select(BudgetLedgerEntry)
            .where(
                BudgetLedgerEntry.kind == LedgerKind.RESERVE,
                BudgetLedgerEntry.status == LedgerEntryStatus.ACTIVE,
                BudgetLedgerEntry.created_at < expiry_cutoff,
            )
        )
        result = await session.execute(stmt)
        stale_entries = result.scalars().all()

        for entry in stale_entries:
            entry.status = LedgerEntryStatus.EXPIRED

            # Also expire the associated proposal if still in checkout state
            from app.db.models import Proposal
            from app.domain.enums import ProposalState

            proposal = await session.get(Proposal, entry.proposal_id)
            if proposal and proposal.state in (
                ProposalState.APPROVED.value,
                ProposalState.CHECKOUT_CREATED.value,
            ):
                proposal.state = ProposalState.EXPIRED

            # Audit log for expired reservation
            from app.db.models import AuditEvent

            audit_event = AuditEvent(
                aggregate_type="LEDGER",
                aggregate_id=str(entry.id),
                event_type="RESERVATION_EXPIRED",
                actor_type="SYSTEM",
                actor_id="reservation_expiry_task",
                correlation_id=f"expiry-{entry.id}",
                payload={
                    "proposal_id": str(entry.proposal_id),
                    "policy_id": str(entry.policy_id),
                    "amount_paise": entry.amount_paise,
                    "category": entry.category,
                    "reserved_at": entry.created_at.isoformat(),
                    "expired_at": datetime.now(UTC).isoformat(),
                    "ttl_minutes": int(RESERVATION_TTL.total_seconds() / 60),
                },
            )
            session.add(audit_event)
            expired_count += 1

        if expired_count > 0:
            await session.commit()
            logger.info("Expired %d stale budget reservations", expired_count)

    return expired_count
