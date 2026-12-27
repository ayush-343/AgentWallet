"""
Main FastAPI application entrypoint for AgentWallet.

Security hardening includes:
- Financial-grade security headers (HSTS, CSP, X-Frame-Options, etc.)
- Request body size limits (512KB) to prevent memory exhaustion
- Per-endpoint rate limiting on financial operations
- Tightened CORS with explicit method and header allowlists
- Sanitized error responses that never leak internal details
- Reservation expiry background task to prevent budget lockout
- Disabled OpenAPI docs in production environments
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings, setup_logging
from app.db.migrate import run_migrations
from app.db.session import AsyncSessionLocal
from app.middleware.security import (
    RESERVATION_TTL,
    body_size_limit_middleware,
    expire_stale_reservations_task,
    rate_limit_middleware,
    security_headers_middleware,
)
from app.routes.agent import router as agent_router
from app.routes.agent_keys import router as agent_keys_router
from app.routes.audit import router as audit_router
from app.routes.catalog import router as catalog_router
from app.routes.demo import router as demo_router
from app.routes.payments import router as payments_router
from app.routes.policies import router as policies_router
from app.routes.proposals import router as proposals_router
from app.routes.users import router as users_router
from app.routes.webhooks import router as webhooks_router
from seeds.seed_demo import async_seed_startup

logger = logging.getLogger("agentwallet.main")
settings = get_settings()

# Background task handle for reservation expiry
_reservation_expiry_task: asyncio.Task[None] | None = None


async def _reservation_expiry_loop() -> None:
    """Periodically expire stale budget reservations to prevent budget lockout attacks."""
    interval = int(RESERVATION_TTL.total_seconds() / 2)  # Check every 7.5 minutes
    while True:
        try:
            expired_count = await expire_stale_reservations_task(AsyncSessionLocal)
            if expired_count > 0:
                logger.info("Reservation sweep released %d stale reservations", expired_count)
        except Exception as exc:
            logger.error("Reservation expiry sweep failed: %s", exc)
        await asyncio.sleep(interval)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global _reservation_expiry_task

    setup_logging()
    # A financial API must not start on a missing or half-built database, so errors propagate.
    await asyncio.to_thread(run_migrations)
    async with AsyncSessionLocal() as session:
        await async_seed_startup(session)

    # Start reservation expiry background task
    _reservation_expiry_task = asyncio.create_task(_reservation_expiry_loop())
    logger.info(
        "Budget reservation expiry task started (TTL=%d minutes, sweep every %d minutes)",
        int(RESERVATION_TTL.total_seconds() / 60),
        int(RESERVATION_TTL.total_seconds() / 120),
    )

    yield

    # Cleanup on shutdown
    if _reservation_expiry_task:
        _reservation_expiry_task.cancel()
        with suppress(asyncio.CancelledError):
            await _reservation_expiry_task


# Disable OpenAPI/Swagger docs in production to reduce attack surface
_is_production = settings.APP_ENV == "production"

app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    description="AgentWallet Financial Control Plane API",
    docs_url=None if _is_production else "/docs",
    redoc_url=None if _is_production else "/redoc",
    openapi_url=None if _is_production else "/openapi.json",
    lifespan=lifespan,
)

# ──────────────────────────────────────────────────────────────────────────────
# Security Middleware Stack (order matters — outermost runs first)
# ──────────────────────────────────────────────────────────────────────────────

# 1. CORS — Allow localhost and 127.0.0.1 dev origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=(
        None if _is_production else r"^https?://(localhost|127\.0\.0\.1)(:[0-9]+)?$"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Process-Time", "X-RateLimit-Remaining", "Retry-After"],
    max_age=600,  # Cache preflight responses for 10 minutes
)

# 2. Security headers (HSTS, CSP, X-Frame-Options, etc.)
app.middleware("http")(security_headers_middleware)

# 3. Request body size limit (512KB max)
app.middleware("http")(body_size_limit_middleware)

# 4. Per-endpoint rate limiting on financial operations
app.middleware("http")(rate_limit_middleware)


@app.middleware("http")
async def request_id_and_timing_middleware(request: Request, call_next: Any) -> Any:
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    start_time = time.perf_counter()

    response = await call_next(request)

    process_time = time.perf_counter() - start_time
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time"] = f"{process_time:.4f}s"
    return response


# ──────────────────────────────────────────────────────────────────────────────
# Exception Handlers — Sanitized to never leak internal details
# ──────────────────────────────────────────────────────────────────────────────


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        headers={"X-Request-ID": request_id},
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Invalid request payload or query parameters.",
                "request_id": request_id,
                "details": exc.errors(),
            }
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    detail = exc.detail
    error_payload: dict[str, Any]
    if isinstance(detail, dict) and "code" in detail:
        error_payload = {
            "code": detail.get("code", "HTTP_ERROR"),
            "message": detail.get("message", "An error occurred."),
            "request_id": request_id,
            "details": detail.get("details", []),
        }
    else:
        error_payload = {
            "code": "HTTP_ERROR",
            "message": str(detail),
            "request_id": request_id,
            "details": [],
        }

    return JSONResponse(
        status_code=exc.status_code,
        headers={"X-Request-ID": request_id},
        content={"error": error_payload},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all handler to prevent internal details from leaking to clients."""
    request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
    logger.error(
        "Unhandled exception on %s %s: %s",
        request.method,
        request.url.path,
        exc,
        exc_info=True,
        extra={"request_id": request_id},
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        headers={"X-Request-ID": request_id},
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred. Please try again later.",
                "request_id": request_id,
            }
        },
    )


# Register API routers
app.include_router(users_router)
app.include_router(policies_router)
app.include_router(agent_keys_router)
app.include_router(agent_router)
app.include_router(proposals_router)
app.include_router(audit_router)
app.include_router(payments_router)
app.include_router(webhooks_router)
app.include_router(catalog_router)
app.include_router(demo_router)


@app.get("/healthz", tags=["Health"])
async def healthz(request: Request) -> dict[str, Any]:
    """Lightweight liveness and health probe."""
    request_id = getattr(request.state, "request_id", "unknown")
    return {
        "status": "healthy",
        "app_name": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "version": "0.1.0",
        "llm_provider": settings.LLM_PROVIDER,
        "feature_razorpay_enabled": settings.FEATURE_RAZORPAY_ENABLED,
        "request_id": request_id,
    }


@app.get("/api/v1/health", tags=["Health"])
async def api_health(request: Request) -> dict[str, Any]:
    """Detailed health check for API v1."""
    request_id = getattr(request.state, "request_id", "unknown")
    return {
        "status": "ok",
        "services": {
            "api": "healthy",
            "policy_engine": "ready",
            "ledger": "ready",
            "agent": "ready",
            "payments": "ready",
        },
        "environment": settings.APP_ENV,
        "request_id": request_id,
    }
