from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MessageLog


class MessageRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_idempotency_key(self, key: str) -> MessageLog | None:
        return self.db.scalar(select(MessageLog).where(MessageLog.idempotency_key == key))

    def add(self, log: MessageLog) -> MessageLog:
        self.db.add(log)
        self.db.flush()
        return log

    def list_by_cafe(self, cafe_id: str, limit: int = 100) -> list[MessageLog]:
        stmt = (
            select(MessageLog)
            .where(MessageLog.cafe_id == cafe_id)
            .order_by(MessageLog.sent_at.desc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())
