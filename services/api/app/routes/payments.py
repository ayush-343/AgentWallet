"""
API routes for Payment Verification (/api/v1/payments/verify).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
from app.dependencies import get_current_user, get_db
from app.payment.service import InvalidSignatureError, PaymentService
from app.schemas.payment import PaymentVerifyRequest, PaymentVerifyResponse

router = APIRouter(prefix="/api/v1/payments", tags=["Payments"])


@router.post("/verify", response_model=PaymentVerifyResponse)
async def verify_payment(
    verify_in: PaymentVerifyRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    x_request_id: str | None = Header(default=None, alias="X-Request-ID"),
) -> PaymentVerifyResponse:
    """Verify Razorpay payment signature from browser checkout and capture spend."""
    correlation_id = x_request_id or getattr(request.state, "request_id", None)
    payment_service = PaymentService(db)

    try:
        result = await payment_service.verify_payment(
            proposal_id=verify_in.proposal_id,
            payment_id=verify_in.razorpay_payment_id,
            order_id=verify_in.razorpay_order_id,
            signature=verify_in.razorpay_signature,
            user_id=current_user.id,
            correlation_id=correlation_id,
        )
        await db.commit()
        return PaymentVerifyResponse(
            proposal_id=result.proposal_id,
            payment_id=result.payment_id,
            order_id=result.order_id,
            state=result.state,
            status=result.status,
            amount_paise=result.amount_paise,
            currency=result.currency,
        )
    except InvalidSignatureError as err:
        await db.commit()  # commit failed verification attempt record
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_SIGNATURE", "message": str(err)},
        ) from err
    except ValueError as err:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(err)},
        ) from err
