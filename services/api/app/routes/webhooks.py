"""
API routes for Razorpay Inbound Webhooks (/api/v1/webhooks/razorpay).
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.payment.service import InvalidSignatureError, PaymentService
from app.schemas.payment import WebhookResponse

router = APIRouter(prefix="/api/v1/webhooks", tags=["Webhooks"])
logger = logging.getLogger("agentwallet.webhooks")


@router.post("/razorpay", response_model=WebhookResponse, status_code=status.HTTP_200_OK)
async def razorpay_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_razorpay_signature: str | None = Header(default=None, alias="X-Razorpay-Signature"),
    x_razorpay_event_id: str | None = Header(default=None, alias="X-Razorpay-Event-Id"),
    x_request_id: str | None = Header(default=None, alias="X-Request-ID"),
) -> WebhookResponse:
    """Process inbound cryptographically verified webhooks from Razorpay."""
    correlation_id = x_request_id or getattr(request.state, "request_id", None)
    raw_body = await request.body()

    payment_service = PaymentService(db)

    try:
        result = await payment_service.process_webhook(
            raw_body=raw_body,
            signature=x_razorpay_signature,
            event_id=x_razorpay_event_id,
            correlation_id=correlation_id,
        )
        await db.commit()
        return WebhookResponse(
            status=result["status"],
            event_id=result["event_id"],
            event_type=result.get("event_type"),
        )
    except InvalidSignatureError as err:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_SIGNATURE", "message": str(err)},
        ) from err
    except Exception as err:
        await db.rollback()
        logger.error("Webhook processing failed: %s", err, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "WEBHOOK_ERROR", "message": "Webhook processing failed."},
        ) from err
