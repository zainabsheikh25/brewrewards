from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_admin
from app.models import Staff
from app.repositories.audit_repo import AuditRepository
from app.schemas import AdminCafeUpdateRequest, AdminCreateCafeRequest
from app.services.admin_service import AdminService

router = APIRouter(prefix="/admin", tags=["Platform Admin"])


@router.get("/overview")
def admin_overview(
    _admin: Staff = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return AdminService(db).overview()


@router.post("/cafes", status_code=201)
def admin_create_cafe(
    payload: AdminCreateCafeRequest,
    admin: Staff = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return AdminService(db).create_cafe(payload, actor=admin)


@router.patch("/cafes/{cafe_id}")
def admin_update_cafe(
    cafe_id: str,
    payload: AdminCafeUpdateRequest,
    admin: Staff = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return AdminService(db).update_cafe(cafe_id, payload, actor=admin)


@router.get("/audit-logs")
def admin_audit_logs(
    _admin: Staff = Depends(require_admin),
    db: Session = Depends(get_db),
):
    logs = AuditRepository(db).list_all(limit=100)
    return [
        {
            "id": l.id,
            "cafe_id": l.cafe_id,
            "action": l.action,
            "actor_label": l.actor_label,
            "entity_type": l.entity_type,
            "details": json.loads(l.details_json or "{}"),
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
