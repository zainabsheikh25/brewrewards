from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class StaffRole(str, enum.Enum):
    admin = "admin"
    owner = "owner"
    staff = "staff"


class MembershipStatus(str, enum.Enum):
    enrolled = "enrolled"
    collecting = "collecting"
    reward_earned = "reward_earned"
    redeemed = "redeemed"


class WalletSyncStatus(str, enum.Enum):
    pending = "pending"
    synced = "synced"
    failed = "failed"


class MessageType(str, enum.Enum):
    inactivity_reminder = "inactivity_reminder"
    nearby_alert = "nearby_alert"
    welcome_card = "welcome_card"


class MessageStatus(str, enum.Enum):
    sent = "sent"
    failed = "failed"
    skipped_no_consent = "skipped_no_consent"
    skipped_cooldown = "skipped_cooldown"


class OutboxStatus(str, enum.Enum):
    pending = "pending"
    completed = "completed"
    failed = "failed"


class Cafe(Base):
    __tablename__ = "cafes"
    __table_args__ = (
        CheckConstraint("stamps_required >= 1 AND stamps_required <= 30", name="ck_cafe_stamps_required"),
        CheckConstraint("cooldown_minutes >= 0", name="ck_cafe_cooldown_nonneg"),
        CheckConstraint("daily_stamp_limit >= 1", name="ck_cafe_daily_limit_pos"),
        CheckConstraint("inactivity_days >= 1", name="ck_cafe_inactivity_days_pos"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    description: Mapped[str] = mapped_column(String(280), nullable=False, default="")
    address: Mapped[str] = mapped_column(String(200), nullable=False, default="")

    # Reward & anti-fraud rules (fixes report gaps: cooldown & daily limit missing in ERD)
    stamps_required: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    reward: Mapped[str] = mapped_column(String(160), nullable=False, default="Free handcrafted coffee")
    cooldown_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    daily_stamp_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    inactivity_days: Mapped[int] = mapped_column(Integer, nullable=False, default=21)

    # Branding & location (nearby notifications)
    brand_color: Mapped[str] = mapped_column(String(16), nullable=False, default="#3E6254")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    nearby_message: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        default="You're near your favorite cup — drop in for a stamp today!",
    )

    # Wallet integration
    wallet_class_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    wallet_provider: Mapped[str] = mapped_column(String(40), nullable=False, default="google_wallet")

    # Tenant lifecycle & SaaS tier
    tier: Mapped[str] = mapped_column(String(24), nullable=False, default="pro")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    simulate_wallet_failure: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    staff_members: Mapped[list[Staff]] = relationship(back_populates="cafe", cascade="all, delete-orphan")
    memberships: Mapped[list[Membership]] = relationship(back_populates="cafe", cascade="all, delete-orphan")


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(160), nullable=True)
    birth_day_month: Mapped[str | None] = mapped_column(String(5), nullable=True)  # MM-DD, optional for later birthday rewards
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    memberships: Mapped[list[Membership]] = relationship(back_populates="customer")


class Staff(Base):
    __tablename__ = "staff"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    # Nullable for platform admins (fixes ERD gap where admin had no café-less representation)
    cafe_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("cafes.id", ondelete="CASCADE"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(160), nullable=False, unique=True, index=True)
    role: Mapped[StaffRole] = mapped_column(Enum(StaffRole), nullable=False, default=StaffRole.staff)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Login throttling state (Section 14 Security)
    failed_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    cafe: Mapped[Cafe | None] = relationship(back_populates="staff_members")


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (
        UniqueConstraint("cafe_id", "customer_id", name="uq_membership_cafe_customer"),
        CheckConstraint("stamp_balance >= 0", name="ck_membership_balance_nonneg"),
        Index("ix_membership_cafe_last_visit", "cafe_id", "last_visit_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    cafe_id: Mapped[str] = mapped_column(String(36), ForeignKey("cafes.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True)
    card_token: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)

    # State machine (p.11): enrolled -> collecting -> reward_earned -> redeemed
    status: Mapped[MembershipStatus] = mapped_column(Enum(MembershipStatus), nullable=False, default=MembershipStatus.enrolled)
    stamp_balance: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lifetime_stamps: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lifetime_redemptions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Separate marketing consent & opt-out tracking (Section 14 Privacy)
    marketing_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    nearby_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    consent_updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    opted_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Wallet pass tracking & retry status (FR3, Reliability, T5)
    wallet_object_id: Mapped[str | None] = mapped_column(String(180), nullable=True)
    wallet_sync_status: Mapped[WalletSyncStatus] = mapped_column(
        Enum(WalletSyncStatus), nullable=False, default=WalletSyncStatus.pending
    )
    wallet_last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    wallet_last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    wallet_retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    last_visit_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    cafe: Mapped[Cafe] = relationship(back_populates="memberships")
    customer: Mapped[Customer] = relationship(back_populates="memberships")
    stamp_events: Mapped[list[StampEvent]] = relationship(back_populates="membership", cascade="all, delete-orphan")
    redemptions: Mapped[list[Redemption]] = relationship(back_populates="membership", cascade="all, delete-orphan")
    message_logs: Mapped[list[MessageLog]] = relationship(back_populates="membership", cascade="all, delete-orphan")


class StampEvent(Base):
    """Append-only stamp ledger (Section 9, page 9)."""
    __tablename__ = "stamp_events"
    __table_args__ = (
        Index("ix_stamp_membership_created", "membership_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    cafe_id: Mapped[str] = mapped_column(String(36), ForeignKey("cafes.id", ondelete="CASCADE"), nullable=False, index=True)
    membership_id: Mapped[str] = mapped_column(String(36), ForeignKey("memberships.id", ondelete="CASCADE"), nullable=False, index=True)
    staff_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("staff.id", ondelete="SET NULL"), nullable=True, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False, unique=True, index=True)
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="scanner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    membership: Mapped[Membership] = relationship(back_populates="stamp_events")


class Redemption(Base):
    """Fixed ERD gap: added staff_id, idempotency_key, stamps_spent, reward_label for T2 & auditability."""
    __tablename__ = "redemptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    cafe_id: Mapped[str] = mapped_column(String(36), ForeignKey("cafes.id", ondelete="CASCADE"), nullable=False, index=True)
    membership_id: Mapped[str] = mapped_column(String(36), ForeignKey("memberships.id", ondelete="CASCADE"), nullable=False, index=True)
    staff_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("staff.id", ondelete="SET NULL"), nullable=True, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False, unique=True, index=True)
    stamps_spent: Mapped[int] = mapped_column(Integer, nullable=False)
    reward_label: Mapped[str] = mapped_column(String(160), nullable=False)
    customer_name_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    redeemed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    membership: Mapped[Membership] = relationship(back_populates="redemptions")


class MessageLog(Base):
    """Fixed ERD gap: added status, channel, content, and weekly dedupe idempotency_key for T4 & T6."""
    __tablename__ = "message_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    cafe_id: Mapped[str] = mapped_column(String(36), ForeignKey("cafes.id", ondelete="CASCADE"), nullable=False, index=True)
    membership_id: Mapped[str] = mapped_column(String(36), ForeignKey("memberships.id", ondelete="CASCADE"), nullable=False, index=True)
    type: Mapped[MessageType] = mapped_column(Enum(MessageType), nullable=False)
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="wallet_push")
    status: Mapped[MessageStatus] = mapped_column(Enum(MessageStatus), nullable=False, default=MessageStatus.sent)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    idempotency_key: Mapped[str | None] = mapped_column(String(160), nullable=True, unique=True, index=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    membership: Mapped[Membership] = relationship(back_populates="message_logs")


class AuditLog(Base):
    """Fixed major MVP gap: Section 4 & 14 require audit logs, missing from Section 9 ERD."""
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_cafe_created", "cafe_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    cafe_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("cafes.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_staff_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("staff.id", ondelete="SET NULL"), nullable=True)
    actor_label: Mapped[str] = mapped_column(String(140), nullable=False, default="system")
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class WalletOutbox(Base):
    """Transactional outbox for reliable Google Wallet pass sync & retries (FR3, T5)."""
    __tablename__ = "wallet_outbox"
    __table_args__ = (
        Index("ix_outbox_status_next_retry", "status", "next_retry_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    cafe_id: Mapped[str] = mapped_column(String(36), ForeignKey("cafes.id", ondelete="CASCADE"), nullable=False, index=True)
    membership_id: Mapped[str] = mapped_column(String(36), ForeignKey("memberships.id", ondelete="CASCADE"), nullable=False, index=True)
    operation: Mapped[str] = mapped_column(String(32), nullable=False)  # create_pass | update_pass | delete_pass
    payload_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[OutboxStatus] = mapped_column(Enum(OutboxStatus), nullable=False, default=OutboxStatus.pending)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_retry_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
