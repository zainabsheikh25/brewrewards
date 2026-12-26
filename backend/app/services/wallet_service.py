from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import OutboxStatus, WalletOutbox, WalletSyncStatus
from app.repositories.membership_repo import MembershipRepository
from app.repositories.wallet_outbox_repo import WalletOutboxRepository
from app.services.wallet_provider import WalletProvider, WalletUnavailableError, get_wallet_provider


class WalletService:
    """Handles transactional outbox enqueueing and retried Google Wallet sync (T5)."""

    def __init__(
        self,
        db: Session,
        outbox_repo: WalletOutboxRepository | None = None,
        membership_repo: MembershipRepository | None = None,
        provider: WalletProvider | None = None,
    ) -> None:
        self.db = db
        self.outbox_repo = outbox_repo or WalletOutboxRepository(db)
        self.membership_repo = membership_repo or MembershipRepository(db)
        self.provider = provider or get_wallet_provider("google_wallet")

    def enqueue(self, *, cafe_id: str, membership_id: str, operation: str, payload: dict) -> WalletOutbox:
        job = WalletOutbox(
            cafe_id=cafe_id,
            membership_id=membership_id,
            operation=operation,
            payload_json=json.dumps(payload),
            status=OutboxStatus.pending,
            attempts=0,
            next_retry_at=datetime.now(timezone.utc),
        )
        return self.outbox_repo.enqueue(job)

    def dispatch_job(self, job: WalletOutbox) -> tuple[bool, str | None]:
        membership = self.membership_repo.get_by_id(job.membership_id)
        if membership is None:
            job.status = OutboxStatus.completed
            job.last_error = "Membership deleted before sync"
            self.db.flush()
            return True, None

        cafe = membership.cafe
        job.attempts += 1
        try:
            if job.operation == "create_pass":
                result = self.provider.create_pass(membership, cafe)
            else:
                result = self.provider.update_pass(membership, cafe)

            membership.wallet_object_id = result.object_id
            membership.wallet_sync_status = WalletSyncStatus.synced
            membership.wallet_last_synced_at = datetime.now(timezone.utc)
            membership.wallet_last_error = None
            job.status = OutboxStatus.completed
            job.last_error = None
            self.db.flush()
            return True, None
        except WalletUnavailableError as exc:
            backoff_seconds = min(300, 15 * (2 ** max(0, job.attempts - 1)))
            job.status = OutboxStatus.failed
            job.last_error = str(exc)
            job.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds)
            membership.wallet_sync_status = WalletSyncStatus.failed
            membership.wallet_last_error = str(exc)
            membership.wallet_retry_count = (membership.wallet_retry_count or 0) + 1
            self.db.flush()
            return False, str(exc)

    def process_due_jobs(self, *, cafe_id: str | None = None, force: bool = False) -> dict:
        if force:
            # Manual owner retry resets next_retry_at for failed/pending jobs
            jobs = self.outbox_repo.list_by_cafe(cafe_id) if cafe_id else self.outbox_repo.list_due()
            target_jobs = [
                j for j in jobs
                if j.status in (OutboxStatus.pending, OutboxStatus.failed) and j.attempts < j.max_attempts + 5
            ]
        else:
            target_jobs = self.outbox_repo.list_due(cafe_id=cafe_id)

        succeeded = 0
        failed = 0
        for job in target_jobs:
            ok, _ = self.dispatch_job(job)
            if ok:
                succeeded += 1
            else:
                failed += 1
        self.db.commit()
        return {"processed": len(target_jobs), "succeeded": succeeded, "failed": failed}
