from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import assert_cafe_access, require_owner_or_above
from app.models import Staff
from app.repositories.cafe_repo import CafeRepository
from app.repositories.message_repo import MessageRepository
from app.schemas import EngagementRunResponse, NearbyTriggerRequest
from app.services.analytics_service import AnalyticsService
from app.services.engagement_service import EngagementService

router = APIRouter(prefix="/cafes", tags=["Analytics & Engagement"])


@router.get("/{cafe_id}/analytics")
def get_analytics(
    cafe_id: str,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    return AnalyticsService(db).get_dashboard(cafe.id)


@router.get("/{cafe_id}/analytics/export")
def export_analytics_csv(
    cafe_id: str,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    csv_data = AnalyticsService(db).export_members_csv(cafe.id)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="brewrewards-{cafe.slug}-members.csv"'},
    )


@router.get("/{cafe_id}/messages")
def list_messages(
    cafe_id: str,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    logs = MessageRepository(db).list_by_cafe(cafe.id, limit=80)
    return [
        {
            "id": m.id,
            "membership_id": m.membership_id,
            "type": m.type.value,
            "channel": m.channel,
            "status": m.status.value,
            "content": m.content,
            "idempotency_key": m.idempotency_key,
            "sent_at": m.sent_at.isoformat(),
        }
        for m in logs
    ]


@router.post("/{cafe_id}/reminders/run", response_model=EngagementRunResponse)
def run_inactivity_reminders(
    cafe_id: str,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    return EngagementService(db).run_inactivity_reminders(cafe.id, actor=user)


@router.post("/{cafe_id}/nearby/trigger", response_model=EngagementRunResponse)
def trigger_nearby_alerts(
    cafe_id: str,
    payload: NearbyTriggerRequest,
    user: Staff = Depends(require_owner_or_above),
    db: Session = Depends(get_db),
):
    cafe = CafeRepository(db).get_by_id_or_slug(cafe_id)
    if cafe is None:
        raise HTTPException(status_code=404, detail="Café not found.")
    assert_cafe_access(user, cafe.id)
    return EngagementService(db).send_nearby_notifications(cafe.id, payload.radius_meters, actor=user)
