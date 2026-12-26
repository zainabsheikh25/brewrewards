from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import OutboxStatus, WalletSyncStatus
from app.repositories.cafe_repo import CafeRepository
from app.repositories.membership_repo import MembershipRepository
from app.repositories.message_repo import MessageRepository
from app.repositories.redemption_repo import RedemptionRepository
from app.repositories.stamp_repo import StampRepository
from app.repositories.wallet_outbox_repo import WalletOutboxRepository
from app.schemas import MemberSummary
from app.security import ensure_utc, mask_phone


class AnalyticsService:
    """Owner dashboard metrics, retention baselines (Section 13), and CSV export."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.cafe_repo = CafeRepository(db)
        self.membership_repo = MembershipRepository(db)
        self.stamp_repo = StampRepository(db)
        self.redemption_repo = RedemptionRepository(db)
        self.message_repo = MessageRepository(db)
        self.outbox_repo = WalletOutboxRepository(db)

    def get_dashboard(self, cafe_id: str) -> dict:
        cafe = self.cafe_repo.get_by_id(cafe_id)
        if cafe is None:
            raise ValueError("Café not found")

        now = datetime.now(timezone.utc)
        inactive_cutoff = now - timedelta(days=cafe.inactivity_days)
        fourteen_days_ago = now - timedelta(days=13)

        memberships = self.membership_repo.list_by_cafe(cafe_id)
        stamps = self.stamp_repo.list_by_cafe(cafe_id, limit=2000)
        redemptions = self.redemption_repo.list_by_cafe(cafe_id, limit=1000)
        messages = self.message_repo.list_by_cafe(cafe_id, limit=200)
        outbox = self.outbox_repo.list_by_cafe(cafe_id, limit=200)

        active_members = 0
        inactive_members = 0
        rewards_ready = 0
        consented_members = 0
        repeat_members = 0
        wallet_failed = 0

        for m in memberships:
            last_touch = ensure_utc(m.last_visit_at) or ensure_utc(m.created_at)
            if last_touch and last_touch >= inactive_cutoff:
                active_members += 1
            else:
                inactive_members += 1
            if m.stamp_balance >= cafe.stamps_required:
                rewards_ready += 1
            if m.marketing_consent and m.opted_out_at is None:
                consented_members += 1
            if m.lifetime_stamps >= 2:
                repeat_members += 1
            if m.wallet_sync_status == WalletSyncStatus.failed:
                wallet_failed += 1

        # 14-day visits & redemptions series
        daily_stamps: dict[str, int] = defaultdict(int)
        daily_redemptions: dict[str, int] = defaultdict(int)
        weekday_counts = [0] * 7  # Mon=0 .. Sun=6

        for s in stamps:
            dt = ensure_utc(s.created_at)
            if dt is None:
                continue
            weekday_counts[dt.weekday()] += 1
            if dt >= fourteen_days_ago:
                daily_stamps[dt.strftime("%Y-%m-%d")] += 1

        for r in redemptions:
            dt = ensure_utc(r.redeemed_at)
            if dt and dt >= fourteen_days_ago:
                daily_redemptions[dt.strftime("%Y-%m-%d")] += 1

        daily_series = []
        for i in range(14):
            day = (fourteen_days_ago + timedelta(days=i)).date()
            key = day.isoformat()
            daily_series.append({
                "date": key,
                "label": day.strftime("%b %d"),
                "stamps": daily_stamps.get(key, 0),
                "redemptions": daily_redemptions.get(key, 0),
            })

        day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        weekday_demand = [{"day": day_names[i], "visits": weekday_counts[i]} for i in range(7)]

        total_members = len(memberships)
        retention_rate = round((active_members / total_members) * 100, 1) if total_members else 0.0
        repeat_rate = round((repeat_members / total_members) * 100, 1) if total_members else 0.0
        consent_rate = round((consented_members / total_members) * 100, 1) if total_members else 0.0
        pending_outbox = sum(1 for j in outbox if j.status in (OutboxStatus.pending, OutboxStatus.failed))

        return {
            "cafe": {
                "id": cafe.id,
                "name": cafe.name,
                "slug": cafe.slug,
                "stamps_required": cafe.stamps_required,
                "reward": cafe.reward,
                "cooldown_minutes": cafe.cooldown_minutes,
                "daily_stamp_limit": cafe.daily_stamp_limit,
                "inactivity_days": cafe.inactivity_days,
                "simulate_wallet_failure": cafe.simulate_wallet_failure,
                "brand_color": cafe.brand_color,
            },
            "summary": {
                "total_members": total_members,
                "active_members": active_members,
                "inactive_members": inactive_members,
                "rewards_ready": rewards_ready,
                "total_stamps": len(stamps),
                "total_redemptions": len(redemptions),
                "retention_rate": retention_rate,
                "repeat_rate": repeat_rate,
                "consent_rate": consent_rate,
                "consented_members": consented_members,
                "messages_sent": sum(1 for msg in messages if msg.status.value == "sent"),
                "wallet_failed_count": wallet_failed,
                "pending_outbox_jobs": pending_outbox,
            },
            "daily_series": daily_series,
            "weekday_demand": weekday_demand,
            "recent_redemptions": [
                {
                    "id": r.id,
                    "reward_label": r.reward_label,
                    "stamps_spent": r.stamps_spent,
                    "redeemed_at": r.redeemed_at.isoformat(),
                }
                for r in redemptions[:8]
            ],
        }

    def list_members(self, cafe_id: str, filter_mode: str = "all", search: str = "") -> list[MemberSummary]:
        cafe = self.cafe_repo.get_by_id(cafe_id)
        if cafe is None:
            raise ValueError("Café not found")
        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(days=cafe.inactivity_days)
        q = search.strip().lower()

        items: list[MemberSummary] = []
        for m in self.membership_repo.list_by_cafe(cafe_id):
            if q and q not in m.customer.name.lower() and q not in m.card_token.lower():
                continue
            last_touch = ensure_utc(m.last_visit_at) or ensure_utc(m.created_at)
            days_since = max(0, int((now - last_touch).total_seconds() // 86400)) if last_touch else None
            is_inactive = last_touch < cutoff if last_touch else True

            if filter_mode == "active" and is_inactive:
                continue
            if filter_mode == "inactive" and not is_inactive:
                continue
            if filter_mode == "reward_ready" and m.stamp_balance < cafe.stamps_required:
                continue
            if filter_mode == "consented" and not m.marketing_consent:
                continue

            items.append(
                MemberSummary(
                    id=m.id,
                    card_token=m.card_token,
                    customer_name=m.customer.name,
                    phone_masked=mask_phone(m.customer.phone),
                    email=m.customer.email,
                    status=m.status.value,
                    stamp_balance=m.stamp_balance,
                    stamps_required=cafe.stamps_required,
                    lifetime_stamps=m.lifetime_stamps,
                    lifetime_redemptions=m.lifetime_redemptions,
                    marketing_consent=m.marketing_consent,
                    nearby_consent=m.nearby_consent,
                    wallet_sync_status=m.wallet_sync_status.value,
                    wallet_retry_count=m.wallet_retry_count,
                    last_visit_at=m.last_visit_at,
                    days_since_visit=days_since,
                    is_inactive=is_inactive,
                    created_at=m.created_at,
                )
            )
        return items

    def export_members_csv(self, cafe_id: str) -> str:
        members = self.list_members(cafe_id)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "Card Token",
            "Customer Name",
            "Phone (Masked)",
            "Status",
            "Stamp Balance",
            "Stamps Required",
            "Lifetime Stamps",
            "Lifetime Redemptions",
            "Marketing Consent",
            "Nearby Consent",
            "Wallet Sync Status",
            "Days Since Visit",
            "Inactive",
            "Joined At",
        ])
        for m in members:
            writer.writerow([
                m.card_token,
                m.customer_name,
                m.phone_masked,
                m.status,
                m.stamp_balance,
                m.stamps_required,
                m.lifetime_stamps,
                m.lifetime_redemptions,
                "Yes" if m.marketing_consent else "No",
                "Yes" if m.nearby_consent else "No",
                m.wallet_sync_status,
                m.days_since_visit if m.days_since_visit is not None else "",
                "Yes" if m.is_inactive else "No",
                m.created_at.isoformat(),
            ])
        return buf.getvalue()
