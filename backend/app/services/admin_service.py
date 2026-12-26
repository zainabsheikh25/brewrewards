from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Cafe, Membership, Redemption, Staff, StaffRole, StampEvent, WalletOutbox, OutboxStatus
from app.repositories.audit_repo import AuditRepository
from app.repositories.cafe_repo import CafeRepository
from app.repositories.staff_repo import StaffRepository
from app.schemas import AdminCafeUpdateRequest, AdminCreateCafeRequest
from app.security import hash_password


class AdminService:
    """Platform admin management of cafés, lifecycle, and abuse visibility (Use case p.4)."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.cafe_repo = CafeRepository(db)
        self.staff_repo = StaffRepository(db)
        self.audit_repo = AuditRepository(db)

    def overview(self) -> dict:
        cafes = self.cafe_repo.list_all()
        items = []
        total_members = 0
        total_stamps = 0
        total_redemptions = 0
        for cafe in cafes:
            m_count = int(self.db.scalar(select(func.count(Membership.id)).where(Membership.cafe_id == cafe.id)) or 0)
            s_count = int(self.db.scalar(select(func.count(StampEvent.id)).where(StampEvent.cafe_id == cafe.id)) or 0)
            r_count = int(self.db.scalar(select(func.count(Redemption.id)).where(Redemption.cafe_id == cafe.id)) or 0)
            staff_count = int(self.db.scalar(select(func.count(Staff.id)).where(Staff.cafe_id == cafe.id)) or 0)
            failed_jobs = int(
                self.db.scalar(
                    select(func.count(WalletOutbox.id)).where(
                        WalletOutbox.cafe_id == cafe.id,
                        WalletOutbox.status == OutboxStatus.failed,
                    )
                )
                or 0
            )
            total_members += m_count
            total_stamps += s_count
            total_redemptions += r_count
            items.append({
                "id": cafe.id,
                "name": cafe.name,
                "slug": cafe.slug,
                "address": cafe.address,
                "tier": cafe.tier,
                "is_active": cafe.is_active,
                "stamps_required": cafe.stamps_required,
                "reward": cafe.reward,
                "brand_color": cafe.brand_color,
                "simulate_wallet_failure": cafe.simulate_wallet_failure,
                "member_count": m_count,
                "stamp_count": s_count,
                "redemption_count": r_count,
                "staff_count": staff_count,
                "failed_wallet_jobs": failed_jobs,
                "created_at": cafe.created_at.isoformat(),
            })

        return {
            "summary": {
                "total_cafes": len(cafes),
                "active_cafes": sum(1 for c in cafes if c.is_active),
                "total_members": total_members,
                "total_stamps": total_stamps,
                "total_redemptions": total_redemptions,
            },
            "cafes": items,
        }

    def create_cafe(self, payload: AdminCreateCafeRequest, actor: Staff) -> dict:
        if self.cafe_repo.get_by_slug(payload.slug):
            raise HTTPException(status_code=409, detail="A café with that slug already exists.")
        if self.staff_repo.get_by_email(payload.owner_email):
            raise HTTPException(status_code=409, detail="Owner email is already registered.")

        cafe = Cafe(
            name=payload.name.strip(),
            slug=payload.slug.strip().lower(),
            address=payload.address.strip(),
            description=payload.description.strip(),
            stamps_required=payload.stamps_required,
            reward=payload.reward.strip(),
            tier=payload.tier,
            brand_color=payload.brand_color,
            wallet_class_id=f"3388000000022.brewrewards_{payload.slug.replace('-', '_')}",
            is_active=True,
        )
        self.cafe_repo.add(cafe)

        owner = Staff(
            cafe_id=cafe.id,
            name=payload.owner_name.strip(),
            email=payload.owner_email.lower().strip(),
            role=StaffRole.owner,
            password_hash=hash_password(payload.owner_password),
            is_active=True,
        )
        self.staff_repo.add(owner)
        self.audit_repo.record(
            cafe_id=cafe.id,
            actor_staff_id=actor.id,
            actor_label=actor.email,
            action="admin.cafe_created",
            entity_type="cafe",
            entity_id=cafe.id,
            details={"name": cafe.name, "slug": cafe.slug, "owner_email": owner.email, "tier": cafe.tier},
        )
        self.db.commit()
        return {"cafe_id": cafe.id, "slug": cafe.slug, "owner_email": owner.email}

    def update_cafe(self, cafe_id: str, payload: AdminCafeUpdateRequest, actor: Staff) -> dict:
        cafe = self.cafe_repo.get_by_id(cafe_id)
        if cafe is None:
            raise HTTPException(status_code=404, detail="Café not found.")
        changes = payload.model_dump(exclude_unset=True)
        for k, v in changes.items():
            setattr(cafe, k, v)
        self.cafe_repo.save(cafe)
        self.audit_repo.record(
            cafe_id=cafe.id,
            actor_staff_id=actor.id,
            actor_label=actor.email,
            action="admin.cafe_updated",
            entity_type="cafe",
            entity_id=cafe.id,
            details=changes,
        )
        self.db.commit()
        return {"id": cafe.id, "is_active": cafe.is_active, "tier": cafe.tier}
