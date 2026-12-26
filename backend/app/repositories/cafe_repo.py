from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Cafe


class CafeRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, cafe_id: str) -> Cafe | None:
        return self.db.get(Cafe, cafe_id)

    def get_by_slug(self, slug: str) -> Cafe | None:
        return self.db.scalar(select(Cafe).where(Cafe.slug == slug))

    def get_by_id_or_slug(self, identifier: str) -> Cafe | None:
        cafe = self.get_by_id(identifier)
        if cafe is not None:
            return cafe
        return self.get_by_slug(identifier)

    def list_all(self) -> list[Cafe]:
        return list(self.db.scalars(select(Cafe).order_by(Cafe.created_at.desc())).all())

    def add(self, cafe: Cafe) -> Cafe:
        self.db.add(cafe)
        self.db.flush()
        return cafe

    def save(self, cafe: Cafe) -> Cafe:
        self.db.add(cafe)
        self.db.flush()
        return cafe
