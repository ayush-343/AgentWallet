"""
API routes for Catalog Item discovery (/api/v1/catalog).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.search import search
from app.dependencies import get_caller, get_db
from app.repositories.catalog_repo import CatalogRepository

router = APIRouter(prefix="/api/v1/catalog", tags=["Catalog"], dependencies=[Depends(get_caller)])


class CatalogItemResponse(BaseModel):
    id: str
    merchant_id: str
    merchant_name: str
    name: str
    description: str
    category: str
    amount_paise: int
    currency: str
    trust_inputs: dict[str, Any]


@router.get("", response_model=list[CatalogItemResponse])
async def list_catalog_items(
    category: str | None = None,
    query: str | None = Query(default=None, max_length=200, description="Words to search for"),
    db: AsyncSession = Depends(get_db),
) -> list[CatalogItemResponse]:
    """Everything the shop sells, one category of it, or the best matches for a few words."""
    catalog = CatalogRepository(db)
    items = await (catalog.get_by_category(category) if category else catalog.list_all())
    if query is not None:
        items = search(items, query)
    return [
        CatalogItemResponse(
            id=item.id,
            merchant_id=item.merchant_id,
            merchant_name=item.merchant_name,
            name=item.name,
            description=item.description,
            category=item.category,
            amount_paise=item.amount_paise,
            currency=item.currency,
            trust_inputs=item.trust_inputs or {},
        )
        for item in items
    ]
