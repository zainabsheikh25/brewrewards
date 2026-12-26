from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import OutboxStatus, WalletOutbox


class WalletOutboxRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def enqueue(self, job: WalletOutbox) -> WalletOutbox:
        self.db.add(job)
        self.db.flush()
        return job

    def get_by_id(self, job_id: str) -> WalletOutbox | None:
        return self.db.get(WalletOutbox, job_id)

    def list_due(self, cafe_id: str | None = None, limit: int = 50) -> list[WalletOutbox]:
        now = datetime.now(timezone.utc)
        stmt = select(WalletOutbox).where(
            WalletOutbox.status.in_([OutboxStatus.pending, OutboxStatus.failed]),
            WalletOutbox.next_retry_at <= now,
            WalletOutbox.attempts < WalletOutbox.max_attempts,
        )
        if cafe_id is not None:
            stmt = stmt.where(WalletOutbox.cafe_id == cafe_id)
        stmt = stmt.order_by(WalletOutbox.created_at.asc()).limit(limit)
        return list(self.db.scalars(stmt).all())

    def list_by_cafe(self, cafe_id: str, limit: int = 60) -> list[WalletOutbox]:
        stmt = (
            select(WalletOutbox)
            .where(WalletOutbox.cafe_id == cafe_id)
            .order_by(WalletOutbox.created_at.desc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())
