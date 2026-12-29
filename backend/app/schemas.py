from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# --- Auth ---
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    role: str
    cafe_id: str | None
    cafe_name: str | None = None
    cafe_slug: str | None = None
    is_active: bool
    last_login_at: datetime | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserSummary


# --- Public Cafe & Join ---
class CafePublicResponse(BaseModel):
    id: str
    name: str
    slug: str
    description: str
    address: str
    stamps_required: int
    reward: str
    cooldown_minutes: int
    daily_stamp_limit: int
    brand_color: str
    is_active: bool
    nearby_message: str


class JoinCafeRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=7, max_length=32)
    email: EmailStr | None = None
    birth_day_month: str | None = Field(default=None, max_length=5)
    marketing_consent: bool = False
    nearby_consent: bool = False

    @field_validator("birth_day_month")
    @classmethod
    def validate_mmdd(cls, v: str | None) -> str | None:
        if not v:
            return None
        parts = v.strip().split("-")
        if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
            raise ValueError("Use MM-DD format")
        m, d = int(parts[0]), int(parts[1])
        if not (1 <= m <= 12 and 1 <= d <= 31):
            raise ValueError("Invalid month/day")
        return f"{m:02d}-{d:02d}"


class PublicJoinRequest(JoinCafeRequest):
    """Counter QR sign-up: username and password create the customer's login."""
    username: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_.]+$")
    password: str = Field(min_length=8, max_length=128)


class CardResponse(BaseModel):
    membership_id: str
    card_token: str
    cafe_id: str
    cafe_name: str
    cafe_slug: str
    cafe_address: str
    brand_color: str
    customer_name: str
    customer_phone_masked: str
    status: str
    stamp_balance: int
    stamps_required: int
    reward: str
    reward_available: bool
    lifetime_stamps: int
    lifetime_redemptions: int
    marketing_consent: bool
    nearby_consent: bool
    opted_out_at: datetime | None
    wallet_sync_status: str
    wallet_object_id: str | None
    wallet_last_error: str | None
    wallet_retry_count: int
    last_visit_at: datetime | None
    created_at: datetime
    save_to_wallet_url: str
    web_card_url: str
    wallet_mode: str
    already_member: bool = False
    customer_token: str | None = None


class ConsentUpdateRequest(BaseModel):
    marketing_consent: bool
    nearby_consent: bool = False


class WalletLinkResponse(BaseModel):
    mode: Literal["google_wallet_live", "google_wallet_sandbox"]
    save_url: str
    object_id: str
    class_id: str
    payload_preview: dict
    apple_wallet_status: str = "planned_phase_2"
    note: str


# --- Scanner, Stamps, Redemptions ---
class ScanLookupRequest(BaseModel):
    card_token: str = Field(min_length=3, max_length=80)


class ScanLookupResponse(BaseModel):
    membership_id: str
    card_token: str
    customer_name: str
    customer_phone_masked: str
    status: str
    stamp_balance: int
    stamps_required: int
    reward: str
    reward_available: bool
    can_stamp: bool
    can_redeem: bool
    cooldown_remaining_seconds: int
    stamps_today: int
    daily_stamp_limit: int
    block_reason: str | None = None
    last_visit_at: datetime | None
    wallet_sync_status: str
    wallet_retry_count: int
    recent_events: list[dict]


class AddStampRequest(BaseModel):
    card_token: str = Field(min_length=3, max_length=80)
    idempotency_key: str | None = Field(default=None, max_length=120)
    source: str = Field(default="scanner", max_length=24)


class StampActionResponse(BaseModel):
    id: str
    membership_id: str
    card_token: str
    customer_name: str
    stamp_balance: int
    stamps_required: int
    status: str
    reward_available: bool
    idempotent_replay: bool = False
    wallet_sync_status: str
    wallet_error: str | None = None
    latency_ms: float
    created_at: datetime


class RedeemRequest(BaseModel):
    card_token: str = Field(min_length=3, max_length=80)
    idempotency_key: str | None = Field(default=None, max_length=120)
    customer_name_confirmed: bool = True


class RedeemActionResponse(BaseModel):
    id: str
    membership_id: str
    card_token: str
    customer_name: str
    stamps_spent: int
    reward_label: str
    stamp_balance: int
    stamps_required: int
    status: str
    idempotent_replay: bool = False
    wallet_sync_status: str
    wallet_error: str | None = None
    latency_ms: float
    redeemed_at: datetime


# --- Owner Rules, Staff, Analytics ---
class CafeRulesUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=280)
    address: str | None = Field(default=None, max_length=200)
    stamps_required: int | None = Field(default=None, ge=1, le=30)
    reward: str | None = Field(default=None, min_length=2, max_length=160)
    cooldown_minutes: int | None = Field(default=None, ge=0, le=1440)
    daily_stamp_limit: int | None = Field(default=None, ge=1, le=50)
    inactivity_days: int | None = Field(default=None, ge=1, le=180)
    brand_color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    nearby_message: str | None = Field(default=None, max_length=200)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    simulate_wallet_failure: bool | None = None


class CafeDetailResponse(CafePublicResponse):
    inactivity_days: int
    latitude: float | None
    longitude: float | None
    wallet_class_id: str | None
    wallet_provider: str
    tier: str
    simulate_wallet_failure: bool
    created_at: datetime
    updated_at: datetime


class StaffCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Literal["owner", "staff"] = "staff"


class StaffUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    is_active: bool | None = None
    role: Literal["owner", "staff"] | None = None


class MemberSummary(BaseModel):
    id: str
    card_token: str
    customer_name: str
    phone_masked: str
    email: str | None
    status: str
    stamp_balance: int
    stamps_required: int
    lifetime_stamps: int
    lifetime_redemptions: int
    marketing_consent: bool
    nearby_consent: bool
    wallet_sync_status: str
    wallet_retry_count: int
    last_visit_at: datetime | None
    days_since_visit: int | None
    is_inactive: bool
    created_at: datetime


class EngagementRunResponse(BaseModel):
    job_type: str
    sent: int
    skipped_no_consent: int
    skipped_cooldown: int
    total_considered: int
    week_key: str
    messages: list[dict]


class NearbyTriggerRequest(BaseModel):
    radius_meters: int = Field(default=250, ge=50, le=2000)


# --- Admin ---
class AdminCreateCafeRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    address: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=280)
    stamps_required: int = Field(default=8, ge=1, le=30)
    reward: str = Field(default="Free specialty coffee", min_length=2, max_length=160)
    tier: Literal["basic", "pro", "enterprise"] = "pro"
    brand_color: str = Field(default="#3E6254", pattern=r"^#[0-9a-fA-F]{6}$")
    owner_name: str = Field(min_length=2, max_length=120)
    owner_email: EmailStr
    owner_password: str = Field(min_length=8, max_length=128)


class AdminCafeUpdateRequest(BaseModel):
    is_active: bool | None = None
    tier: Literal["basic", "pro", "enterprise"] | None = None
    simulate_wallet_failure: bool | None = None
