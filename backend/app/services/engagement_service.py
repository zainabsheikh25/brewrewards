from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import MessageLog, MessageStatus, MessageType, Staff
from app.repositories.audit_repo import AuditRepository
from app.repositories.cafe_repo import CafeRepository
from app.repositories.membership_repo import MembershipRepository
from app.repositories.message_repo import MessageRepository
from app.schemas import EngagementRunResponse
from app.security import ensure_utc


def current_iso_week_key(now: datetime | None = None) -> str:
    dt = now or datetime.now(timezone.utc)
    iso = dt.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


class EngagementService:
    """Handles FR8 weekly inactivity reminders & FR9 nearby notifications (Tests T4 & T6)."""

    def __init__(
        self,
        db: Session,
        cafe_repo: CafeRepository | None = None,
        membership_repo: MembershipRepository | None = None,
        message_repo: MessageRepository | None = None,
        audit_repo: AuditRepository | None = None,
    ) -> None:
        self.db = db
        self.cafe_repo = cafe_repo or CafeRepository(db)
        self.membership_repo = membership_repo or MembershipRepository(db)
        self.message_repo = message_repo or MessageRepository(db)
        self.audit_repo = audit_repo or AuditRepository(db)

    def run_inactivity_reminders(self, cafe_id: str, actor: Staff | None = None) -> EngagementRunResponse:
        cafe = self.cafe_repo.get_by_id(cafe_id)
        if cafe is None:
            raise ValueError("Café not found")

        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(days=cafe.inactivity_days)
        week_key = current_iso_week_key(now)

        memberships = self.membership_repo.list_by_cafe(cafe_id)
        sent = 0
        skipped_no_consent = 0
        skipped_cooldown = 0
        total_considered = 0
        results: list[dict] = []

        for m in memberships:
            last_touch = ensure_utc(m.last_visit_at) or ensure_utc(m.created_at)
            if last_touch and last_touch > cutoff:
                continue  # Active member — do not remind
            total_considered += 1

            # Test T6: member without consent never receives a message
            if not m.marketing_consent or m.opted_out_at is not None:
                skipped_no_consent += 1
                results.append({
                    "membership_id": m.id,
                    "customer_name": m.customer.name,
                    "status": MessageStatus.skipped_no_consent.value,
                    "reason": "No active marketing consent",
                })
                continue

            # Test T4: at most once per week (unique idempotency key per membership + ISO week)
            idem_key = f"reminder:{m.id}:{week_key}"
            existing = self.message_repo.get_by_idempotency_key(idem_key)
            if existing is not None:
                skipped_cooldown += 1
                results.append({
                    "membership_id": m.id,
                    "customer_name": m.customer.name,
                    "status": MessageStatus.skipped_cooldown.value,
                    "reason": f"Already reminded in {week_key}",
                })
                continue

            remaining = max(0, cafe.stamps_required - m.stamp_balance)
            text = (
                f"Hi {m.customer.name}, we miss you at {cafe.name}! "
                + (
                    f"Your {cafe.reward} is ready to redeem."
                    if remaining == 0
                    else f"Drop in soon — you're just {remaining} stamp(s) away from {cafe.reward}."
                )
            )
            log = MessageLog(
                cafe_id=cafe.id,
                membership_id=m.id,
                type=MessageType.inactivity_reminder,
                channel="wallet_push",
                status=MessageStatus.sent,
                content=text,
                idempotency_key=idem_key,
                sent_at=now,
            )
            self.message_repo.add(log)
            sent += 1
            results.append({
                "membership_id": m.id,
                "customer_name": m.customer.name,
                "status": MessageStatus.sent.value,
                "content": text,
            })

        self.audit_repo.record(
            cafe_id=cafe_id,
            actor_staff_id=actor.id if actor else None,
            actor_label=actor.email if actor else "scheduler",
            action="engagement.inactivity_reminders_run",
            entity_type="cafe",
            entity_id=cafe_id,
            details={
                "week_key": week_key,
                "sent": sent,
                "skipped_no_consent": skipped_no_consent,
                "skipped_cooldown": skipped_cooldown,
            },
        )
        self.db.commit()

        return EngagementRunResponse(
            job_type="inactivity_reminder",
            sent=sent,
            skipped_no_consent=skipped_no_consent,
            skipped_cooldown=skipped_cooldown,
            total_considered=total_considered,
            week_key=week_key,
            messages=results,
        )

    def send_nearby_notifications(self, cafe_id: str, radius_meters: int, actor: Staff) -> EngagementRunResponse:
        cafe = self.cafe_repo.get_by_id(cafe_id)
        if cafe is None:
            raise ValueError("Café not found")

        now = datetime.now(timezone.utc)
        week_key = current_iso_week_key(now)
        memberships = self.membership_repo.list_by_cafe(cafe_id)
        sent = 0
        skipped_no_consent = 0
        skipped_cooldown = 0
        results: list[dict] = []

        for m in memberships:
            if not m.nearby_consent or m.opted_out_at is not None:
                skipped_no_consent += 1
                continue
            idem_key = f"nearby:{m.id}:{now.strftime('%Y-%m-%d')}"
            if self.message_repo.get_by_idempotency_key(idem_key):
                skipped_cooldown += 1
                continue
            text = f"{cafe.nearby_message} ({radius_meters}m geofence preview)"
            self.message_repo.add(
                MessageLog(
                    cafe_id=cafe.id,
                    membership_id=m.id,
                    type=MessageType.nearby_alert,
                    channel="wallet_geofence",
                    status=MessageStatus.sent,
                    content=text,
                    idempotency_key=idem_key,
                    sent_at=now,
                )
            )
            sent += 1
            results.append({
                "membership_id": m.id,
                "customer_name": m.customer.name,
                "status": "sent",
                "content": text,
            })

        self.audit_repo.record(
            cafe_id=cafe_id,
            actor_staff_id=actor.id,
            actor_label=actor.email,
            action="engagement.nearby_alerts_sent",
            entity_type="cafe",
            entity_id=cafe_id,
            details={"radius_meters": radius_meters, "sent": sent},
        )
        self.db.commit()

        return EngagementRunResponse(
            job_type="nearby_alert",
            sent=sent,
            skipped_no_consent=skipped_no_consent,
            skipped_cooldown=skipped_cooldown,
            total_considered=len(memberships),
            week_key=week_key,
            messages=results,
        )
