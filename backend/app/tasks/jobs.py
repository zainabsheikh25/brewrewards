from __future__ import annotations

from app.database import SessionLocal
from app.repositories.cafe_repo import CafeRepository
from app.services.engagement_service import EngagementService
from app.services.wallet_service import WalletService
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.jobs.retry_wallet_outbox")
def retry_wallet_outbox(cafe_id: str | None = None) -> dict:
    db = SessionLocal()
    try:
        return WalletService(db).process_due_jobs(cafe_id=cafe_id)
    finally:
        db.close()


@celery_app.task(name="app.tasks.jobs.send_all_inactivity_reminders")
def send_all_inactivity_reminders() -> list[dict]:
    db = SessionLocal()
    try:
        cafes = CafeRepository(db).list_all()
        results = []
        service = EngagementService(db)
        for cafe in cafes:
            if not cafe.is_active:
                continue
            res = service.run_inactivity_reminders(cafe.id, actor=None)
            results.append({"cafe_id": cafe.id, "sent": res.sent, "skipped_cooldown": res.skipped_cooldown})
        return results
    finally:
        db.close()
