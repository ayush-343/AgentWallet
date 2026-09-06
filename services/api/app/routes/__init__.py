"""API Routes package."""

from app.routes.agent import router as agent_router
from app.routes.agent_keys import router as agent_keys_router
from app.routes.catalog import router as catalog_router
from app.routes.demo import router as demo_router
from app.routes.payments import router as payments_router
from app.routes.policies import router as policies_router
from app.routes.proposals import router as proposals_router
from app.routes.webhooks import router as webhooks_router

__all__ = [
    "policies_router",
    "agent_keys_router",
    "agent_router",
    "proposals_router",
    "payments_router",
    "webhooks_router",
    "catalog_router",
    "demo_router",
]

