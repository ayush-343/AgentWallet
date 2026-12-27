"""
API routes for Catalog Item discovery (/api/v1/catalog).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.catalog import MockCatalogAdapter
from app.dependencies import get_caller, get_db

router = APIRouter(prefix="/api/v1/catalog", tags=["Catalog"], dependencies=[Depends(get_caller)])


class CatalogItemResponse(BaseModel):
    id: str
    merchant_id: str
    merchant_name: str
    name: str
    category: str
    amount_paise: int
    currency: str
    trust_inputs: dict[str, Any]


@router.get("", response_model=list[CatalogItemResponse])
async def list_catalog_items(
    category: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[CatalogItemResponse]:
    """List available verified merchant catalog items."""
    adapter = MockCatalogAdapter(db)
    items = await adapter.list_items(category)
    return [
        CatalogItemResponse(
            id=item.id,
            merchant_id=item.merchant_id,
            merchant_name=item.merchant_name,
            name=item.name,
            category=item.category,
            amount_paise=item.amount_paise,
            currency=item.currency,
            trust_inputs=item.trust_inputs or {},
        )
        for item in items
    ]
