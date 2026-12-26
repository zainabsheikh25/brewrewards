from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Staff


class StaffRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, staff_id: str) -> Staff | None:
        return self.db.get(Staff, staff_id)

    def get_by_email(self, email: str) -> Staff | None:
        return self.db.scalar(select(Staff).where(Staff.email == email.lower().strip()))

    def list_by_cafe(self, cafe_id: str) -> list[Staff]:
        stmt = select(Staff).where(Staff.cafe_id == cafe_id).order_by(Staff.created_at.asc())
        return list(self.db.scalars(stmt).all())

    def add(self, staff: Staff) -> Staff:
        self.db.add(staff)
        self.db.flush()
        return staff

    def save(self, staff: Staff) -> Staff:
        self.db.add(staff)
        self.db.flush()
        return staff
