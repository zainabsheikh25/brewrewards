from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Redemption


class RedemptionRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_idempotency_key(self, key: str) -> Redemption | None:
        return self.db.scalar(select(Redemption).where(Redemption.idempotency_key == key))

    def add(self, redemption: Redemption) -> Redemption:
        self.db.add(redemption)
        self.db.flush()
        return redemption

    def list_by_cafe(self, cafe_id: str, limit: int = 500) -> list[Redemption]:
        stmt = (
            select(Redemption)
            .where(Redemption.cafe_id == cafe_id)
            .order_by(Redemption.redeemed_at.desc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())
