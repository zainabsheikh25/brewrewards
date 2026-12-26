from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_owner_or_above
from app.models import Staff
from app.schemas import CardResponse, ConsentUpdateRequest, WalletLinkResponse
from app.services.loyalty_service import LoyaltyService

router = APIRouter(tags=["Cards & Memberships"])


@router.get("/cards/{card_token}", response_model=CardResponse)
def get_card(card_token: str, db: Session = Depends(get_db)):
    return LoyaltyService(db).get_card(card_token)


@router.get("/cards/{card_token}/wallet-link", response_model=WalletLinkResponse)
def get_wallet_link(card_token: str, db: Session = Depends(get_db)):
    return LoyaltyService(db).get_wallet_link(card_token)


@router.patch("/cards/{card_token}/consent", response_model=CardResponse)
def update_consent(card_token: str, payload: ConsentUpdateRequest, db: Session = Depends(get_db)):
    return LoyaltyService(db).update_card_consent(card_token, payload.marketing_consent, payload.nearby_consent)


@router.delete("/cards/{card_token}")
def delete_card_self_service(card_token: str, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    return LoyaltyService(db).delete_card_self_service(card_token, ip_address=ip)


@router.delete("/memberships/{membership_id}")
def delete_membership(
    membership_id: str,
    request: Request,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return LoyaltyService(db).delete_membership(membership_id, actor=user, ip_address=ip)
