from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_staff_or_above
from app.models import Staff
from app.schemas import (
    AddStampRequest,
    RedeemActionResponse,
    RedeemRequest,
    ScanLookupRequest,
    ScanLookupResponse,
    StampActionResponse,
)
from app.services.loyalty_service import LoyaltyService

router = APIRouter(tags=["Scanner & Loyalty"])


@router.post("/scans/lookup", response_model=ScanLookupResponse)
def scan_lookup(
    payload: ScanLookupRequest,
    user: Staff = Depends(require_staff_or_above),
    db: Session = Depends(get_db),
):
    return LoyaltyService(db).lookup_card(payload.card_token, actor=user)


@router.post("/stamps", response_model=StampActionResponse)
def add_stamp(
    payload: AddStampRequest,
    request: Request,
    idempotency_key_header: str | None = Header(default=None, alias="Idempotency-Key"),
    user: Staff = Depends(require_staff_or_above),
    db: Session = Depends(get_db),
):
    idem_key = idempotency_key_header or payload.idempotency_key or str(uuid.uuid4())
    ip = request.client.host if request.client else None
    return LoyaltyService(db).add_stamp(
        card_token=payload.card_token,
        actor=user,
        idempotency_key=idem_key,
        source=payload.source,
        ip_address=ip,
    )


@router.post("/redemptions", response_model=RedeemActionResponse)
def redeem_reward(
    payload: RedeemRequest,
    request: Request,
    idempotency_key_header: str | None = Header(default=None, alias="Idempotency-Key"),
    user: Staff = Depends(require_staff_or_above),
    db: Session = Depends(get_db),
):
    idem_key = idempotency_key_header or payload.idempotency_key or str(uuid.uuid4())
    ip = request.client.host if request.client else None
    return LoyaltyService(db).redeem(
        card_token=payload.card_token,
        actor=user,
        idempotency_key=idem_key,
        customer_name_confirmed=payload.customer_name_confirmed,
        ip_address=ip,
    )
