from __future__ import annotations

import io
import json

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import assert_cafe_access, require_owner_or_above
from app.models import Staff, StaffRole
from app.repositories.audit_repo import AuditRepository
from app.repositories.cafe_repo import CafeRepository
from app.repositories.staff_repo import StaffRepository
from app.repositories.wallet_outbox_repo import WalletOutboxRepository
from app.routers.customer import block_if_account
from app.schemas import (
    CafeDetailResponse,
    CafePublicResponse,
    CafeRulesUpdate,
    CardResponse,
    JoinCafeRequest,
    MemberSummary,
    StaffCreateRequest,
    StaffUpdateRequest,
    UserSummary,
)
from app.services.analytics_service import AnalyticsService
from app.services.auth_service import AuthService
from app.services.loyalty_service import LoyaltyService, compute_membership_status
from app.services.wallet_service import WalletService

settings = get_settings()
router = APIRouter(prefix="/cafes", tags=["Cafés"])


@router.get("/public", response_model=list[CafePublicResponse])
def list_public_cafes(db: Session = Depends(get_db)):
    cafes = [c for c in CafeRepository(db).list_all() if c.is_active]
    return [
        CafePublicResponse(
            id=c.id,
            name=c.name,
            slug=c.slug,
            description=c.description,
            address=c.address,
            stamps_required=c.stamps_required,
            reward=c.reward,
            cooldown_minutes=c.cooldown_minutes,
            daily_stamp_limit=c.daily_stamp_limit,
            brand_color=c.brand_color,
            is_active=c.is_active,
            nearby_message=c.nearby_message,
        )
        for c in cafes
    ]


@router.get("/{cafe_identifier}/public", response_model=CafePublicResponse)
def get_public_cafe(cafe_identifier: str, db: Session = Depends(get_db)):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_identifier)
    if cafe is None or not cafe.is_active:
        raise HTTPException(status_code=404, detail="Café not found.")
    return CafePublicResponse(
        id=cafe.id,
        name=cafe.name,
        slug=cafe.slug,
        description=cafe.description,
        address=cafe.address,
        stamps_required=cafe.stamps_required,
        reward=cafe.reward,
        cooldown_minutes=cafe.cooldown_minutes,
        daily_stamp_limit=cafe.daily_stamp_limit,
        brand_color=cafe.brand_color,
        is_active=cafe.is_active,
        nearby_message=cafe.nearby_message,
    )


@router.post("/{cafe_identifier}/join", response_model=CardResponse)
def join_cafe(
    cafe_identifier: str,
    payload: JoinCafeRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    block_if_account(db, payload.phone)
    return LoyaltyService(db).join_cafe(cafe_identifier, payload, ip_address=ip)


@router.get("/{cafe_id}/qr")
def get_cafe_qr_svg(cafe_id: str, db: Session = Depends(get_db)):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    join_url = f"{settings.PUBLIC_WEB_URL.rstrip('/')}/join/{cafe.slug}"
    img = qrcode.make(join_url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return Response(content=buf.getvalue(), media_type="image/svg+xml")


@router.get("/{cafe_id}/settings", response_model=CafeDetailResponse)
def get_cafe_settings(
    cafe_id: str,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    return CafeDetailResponse.model_validate(cafe, from_attributes=True)


@router.patch("/{cafe_id}/rules", response_model=CafeDetailResponse)
def update_cafe_rules(
    cafe_id: str,
    payload: CafeRulesUpdate,
    request: Request,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe_repo = CafeRepository(db)
    cafe = cafe_repo.get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)

    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(cafe, field, value)
    cafe_repo.save(cafe)

    # Gap fix: if stamps_required changed, recompute membership statuses cleanly
    if "stamps_required" in changes:
        from app.repositories.membership_repo import MembershipRepository
        m_repo = MembershipRepository(db)
        for m in m_repo.list_by_cafe(cafe.id):
            m.status = compute_membership_status(
                m.stamp_balance, cafe.stamps_required, has_visited=m.last_visit_at is not None
            )
            m_repo.save(m)

    AuditRepository(db).record(
        cafe_id=cafe.id,
        actor_staff_id=user.id,
        actor_label=user.email,
        action="cafe.rules_updated",
        entity_type="cafe",
        entity_id=cafe.id,
        details=changes,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(cafe)
    return CafeDetailResponse.model_validate(cafe, from_attributes=True)


@router.get("/{cafe_id}/members", response_model=list[MemberSummary])
def list_cafe_members(
    cafe_id: str,
    filter: str = Query(default="all", pattern="^(all|active|inactive|reward_ready|consented)$"),
    search: str = Query(default=""),
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    return AnalyticsService(db).list_members(cafe.id, filter_mode=filter, search=search)


@router.get("/{cafe_id}/staff", response_model=list[UserSummary])
def list_cafe_staff(
    cafe_id: str,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    auth_svc = AuthService(db)
    return [auth_svc._to_summary(s) for s in StaffRepository(db).list_by_cafe(cafe.id)]


@router.post("/{cafe_id}/staff", response_model=UserSummary, status_code=201)
def create_cafe_staff(
    cafe_id: str,
    payload: StaffCreateRequest,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    role = StaffRole.owner if payload.role == "owner" else StaffRole.staff
    return AuthService(db).create_staff_account(
        cafe_id=cafe.id,
        name=payload.name,
        email=str(payload.email),
        password=payload.password,
        role=role,
        actor=user,
    )


@router.patch("/{cafe_id}/staff/{staff_id}", response_model=UserSummary)
def update_cafe_staff(
    cafe_id: str,
    staff_id: str,
    payload: StaffUpdateRequest,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    staff_repo = StaffRepository(db)
    target = staff_repo.get_by_id(staff_id)
    if target is None or target.cafe_id != cafe.id:
        raise HTTPException(status_code=404, detail="Staff member not found.")
    changes = payload.model_dump(exclude_unset=True)
    if "role" in changes and changes["role"] is not None:
        changes["role"] = StaffRole(changes["role"])
    for k, v in changes.items():
        setattr(target, k, v)
    staff_repo.save(target)
    AuditRepository(db).record(
        cafe_id=cafe.id,
        actor_staff_id=user.id,
        actor_label=user.email,
        action="staff.updated",
        entity_type="staff",
        entity_id=target.id,
        details={k: (v.value if hasattr(v, "value") else v) for k, v in changes.items()},
    )
    db.commit()
    return AuthService(db)._to_summary(target)


@router.get("/{cafe_id}/audit-logs")
def list_cafe_audit_logs(
    cafe_id: str,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    logs = AuditRepository(db).list_by_cafe(cafe.id, limit=80)
    return [
        {
            "id": l.id,
            "action": l.action,
            "actor_label": l.actor_label,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": json.loads(l.details_json or "{}"),
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]


@router.get("/{cafe_id}/wallet-outbox")
def list_wallet_outbox(
    cafe_id: str,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    jobs = WalletOutboxRepository(db).list_by_cafe(cafe.id, limit=50)
    return [
        {
            "id": j.id,
            "membership_id": j.membership_id,
            "operation": j.operation,
            "status": j.status.value,
            "attempts": j.attempts,
            "last_error": j.last_error,
            "next_retry_at": j.next_retry_at.isoformat(),
            "created_at": j.created_at.isoformat(),
        }
        for j in jobs
    ]


@router.post("/{cafe_id}/wallet-outbox/retry")
def retry_cafe_wallet_outbox(
    cafe_id: str,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    return WalletService(db).process_due_jobs(cafe_id=cafe.id, force=True)
