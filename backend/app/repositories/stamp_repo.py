from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import StampEvent


class StampRepository:
    """Append-only stamp ledger repository (class diagram p.7)."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_idempotency_key(self, key: str) -> StampEvent | None:
        return self.db.scalar(select(StampEvent).where(StampEvent.idempotency_key == key))

    def add_event(self, event: StampEvent) -> StampEvent:
        """Matches class diagram p.7 (+add_event())."""
        self.db.add(event)
        self.db.flush()
        return event

    def list_by_cafe(self, cafe_id: str, limit: int = 500) -> list[StampEvent]:
        stmt = (
            select(StampEvent)
            .where(StampEvent.cafe_id == cafe_id)
            .order_by(StampEvent.created_at.desc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())
