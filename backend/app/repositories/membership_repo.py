from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Customer, Membership, Redemption, StampEvent


class MembershipRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _apply_for_update(self, stmt):
        bind = self.db.get_bind()
        if bind is not None and bind.dialect.name != "sqlite":
            return stmt.with_for_update(of=Membership)
        return stmt

    def get_customer_by_phone(self, phone: str) -> Customer | None:
        return self.db.scalar(select(Customer).where(Customer.phone == phone))

    def add_customer(self, customer: Customer) -> Customer:
        self.db.add(customer)
        self.db.flush()
        return customer

    def get_by_id(self, membership_id: str) -> Membership | None:
        stmt = (
            select(Membership)
            .options(joinedload(Membership.customer), joinedload(Membership.cafe))
            .where(Membership.id == membership_id)
        )
        return self.db.scalar(stmt)

    def get_by_cafe_and_customer(self, cafe_id: str, customer_id: str) -> Membership | None:
        stmt = (
            select(Membership)
            .options(joinedload(Membership.customer), joinedload(Membership.cafe))
            .where(Membership.cafe_id == cafe_id, Membership.customer_id == customer_id)
        )
        return self.db.scalar(stmt)

    def get_by_token(self, card_token: str) -> Membership | None:
        stmt = (
            select(Membership)
            .options(joinedload(Membership.customer), joinedload(Membership.cafe))
            .where(Membership.card_token == card_token)
        )
        return self.db.scalar(stmt)

    def get_for_update_by_token(self, card_token: str) -> Membership | None:
        """Matches class diagram p.7 (+get_for_update())."""
        stmt = (
            select(Membership)
            .options(joinedload(Membership.customer), joinedload(Membership.cafe))
            .where(Membership.card_token == card_token)
        )
        stmt = self._apply_for_update(stmt)
        return self.db.scalar(stmt)

    def list_by_cafe(self, cafe_id: str) -> list[Membership]:
        stmt = (
            select(Membership)
            .options(joinedload(Membership.customer), joinedload(Membership.cafe))
            .where(Membership.cafe_id == cafe_id)
            .order_by(Membership.created_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    def count_stamps_since(self, membership_id: str, since: datetime) -> int:
        stmt = select(func.count(StampEvent.id)).where(
            StampEvent.membership_id == membership_id,
            StampEvent.created_at >= since,
        )
        return int(self.db.scalar(stmt) or 0)

    def get_last_stamp_event(self, membership_id: str) -> StampEvent | None:
        stmt = (
            select(StampEvent)
            .where(StampEvent.membership_id == membership_id)
            .order_by(StampEvent.created_at.desc())
            .limit(1)
        )
        return self.db.scalar(stmt)

    def get_recent_activity(self, membership_id: str, limit: int = 6) -> list[dict]:
        stamps = list(
            self.db.scalars(
                select(StampEvent)
                .where(StampEvent.membership_id == membership_id)
                .order_by(StampEvent.created_at.desc())
                .limit(limit)
            ).all()
        )
        redemptions = list(
            self.db.scalars(
                select(Redemption)
                .where(Redemption.membership_id == membership_id)
                .order_by(Redemption.redeemed_at.desc())
                .limit(limit)
            ).all()
        )
        items = [
            {"kind": "stamp", "label": "+1 stamp", "at": s.created_at.isoformat()}
            for s in stamps
        ] + [
            {"kind": "redemption", "label": f"Redeemed: {r.reward_label}", "at": r.redeemed_at.isoformat()}
            for r in redemptions
        ]
        items.sort(key=lambda x: x["at"], reverse=True)
        return items[:limit]

    def save(self, membership: Membership) -> Membership:
        """Matches class diagram p.7 (+save())."""
        self.db.add(membership)
        self.db.flush()
        return membership

    def delete(self, membership: Membership) -> None:
        customer = membership.customer
        self.db.delete(membership)
        self.db.flush()
        # Clean up orphaned customer PII if they have no other café memberships.
        remaining = int(
            self.db.scalar(select(func.count(Membership.id)).where(Membership.customer_id == customer.id)) or 0
        )
        if remaining == 0:
            self.db.delete(customer)
            self.db.flush()


def start_of_utc_day() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)
