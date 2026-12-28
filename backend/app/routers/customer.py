from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.config import get_settings
from app.database import Base, get_db
from app.models import Cafe, Customer, Membership
from app.schemas import JoinCafeRequest
from app.security import decode_token, hash_password, normalize_phone, rate_limiter, verify_password
from app.services.loyalty_service import LoyaltyService

settings = get_settings()
router = APIRouter(prefix="/customer", tags=["Customer accounts"])


class CustomerAccount(Base):
    __tablename__ = "customer_logins"
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey("customers.id", ondelete="CASCADE"), primary_key=True)
    username: Mapped[str] = mapped_column(String(30), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str
    username: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_.]+$")
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    username: str = Field(max_length=30)
    password: str = Field(max_length=128)


def _limit(request: Request, action: str) -> None:
    ip = request.client.host if request.client else "unknown"
    allowed, _ = rate_limiter.check(f"customer-{action}:{ip}", limit=5, window_seconds=60)
    if not allowed:
        raise HTTPException(429, "Too many attempts. Please wait a minute.")


def _find(db: Session, phone: str) -> Customer | None:
    return db.scalar(select(Customer).where(Customer.phone == normalize_phone(phone)))


def _token(customer_id: str) -> dict:
    exp = datetime.now(timezone.utc) + timedelta(days=7)
    claims = {"sub": customer_id, "type": "customer", "exp": exp}
    return {"token": jwt.encode(claims, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)}


def current_customer(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> Customer:
    try:
        payload = decode_token(authorization.removeprefix("Bearer "), expected_type="customer")
    except jwt.PyJWTError:
        raise HTTPException(401, "Please log in again.")
    customer = db.get(Customer, payload["sub"])
    if customer is None or db.get(CustomerAccount, customer.id) is None:
        raise HTTPException(401, "Please log in again.")
    return customer


def block_if_account(db: Session, phone: str) -> None:
    """A phone number with a password can no longer open cards without logging in."""
    customer = _find(db, phone)
    if customer is not None and db.get(CustomerAccount, customer.id) is not None:
        raise HTTPException(409, "This number has an account. Log in from My Card.")


@router.post("/register")
def register(data: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    _limit(request, "register")
    username = data.username.lower()
    if db.scalar(select(CustomerAccount).where(CustomerAccount.username == username)) is not None:
        raise HTTPException(409, "That username is taken. Try another one.")
    customer = _find(db, data.phone)
    if customer is None:
        customer = Customer(name=data.name.strip(), phone=normalize_phone(data.phone))
        db.add(customer)
        db.flush()
    elif db.get(CustomerAccount, customer.id) is not None:
        raise HTTPException(409, "An account already exists. Please log in.")
    db.add(CustomerAccount(customer_id=customer.id, username=username, password_hash=hash_password(data.password)))
    db.commit()
    return _token(customer.id)


@router.post("/login")
def login(data: LoginRequest, request: Request, db: Session = Depends(get_db)):
    _limit(request, "login")
    account = db.scalar(select(CustomerAccount).where(CustomerAccount.username == data.username.strip().lower()))
    if account is None or not verify_password(data.password, account.password_hash):
        raise HTTPException(401, "Wrong username or password.")
    return _token(account.customer_id)


@router.get("/cards")
def my_cards(customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Cafe, Membership)
        .outerjoin(Membership, (Membership.cafe_id == Cafe.id) & (Membership.customer_id == customer.id))
        .where(Cafe.is_active.is_(True))
        .order_by(Cafe.name)
    ).all()
    return {
        "name": customer.name,
        "cafes": [
            {"slug": c.slug, "name": c.name, "token": m.card_token if m else None,
             "stamps": m.stamp_balance if m else 0, "required": c.stamps_required}
            for c, m in rows
        ],
    }


@router.post("/cafes/{slug}")
def add_card(slug: str, request: Request, customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    data = JoinCafeRequest(name=customer.name, phone=customer.phone, marketing_consent=False, nearby_consent=False)
    ip = request.client.host if request.client else None
    return LoyaltyService(db).join_cafe(slug, data, ip_address=ip)
