from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import transaction_lock
from app.models import (
    Cafe,
    Customer,
    Membership,
    MembershipStatus,
    Redemption,
    Staff,
    StaffRole,
    StampEvent,
    WalletSyncStatus,
)
from app.repositories.audit_repo import AuditRepository
from app.repositories.cafe_repo import CafeRepository
from app.repositories.membership_repo import MembershipRepository, start_of_utc_day
from app.repositories.redemption_repo import RedemptionRepository
from app.repositories.stamp_repo import StampRepository
from app.schemas import (
    CardResponse,
    JoinCafeRequest,
    RedeemActionResponse,
    ScanLookupResponse,
    StampActionResponse,
    WalletLinkResponse,
)
from app.security import (
    ensure_utc,
    generate_card_token,
    mask_phone,
    normalize_phone,
    rate_limiter,
)
from app.services.wallet_provider import WalletProvider, WalletUnavailableError, get_wallet_provider
from app.services.wallet_service import WalletService

settings = get_settings()


def compute_membership_status(balance: int, stamps_required: int, just_redeemed: bool = False, has_visited: bool = False) -> MembershipStatus:
    if balance >= stamps_required:
        return MembershipStatus.reward_earned
    if just_redeemed and balance == 0:
        return MembershipStatus.redeemed
    if balance > 0 or has_visited:
        return MembershipStatus.collecting
    return MembershipStatus.enrolled


class LoyaltyService:
    """Core domain service matching the class diagram (page 7) and state machine (page 11)."""

    def __init__(
        self,
        db: Session,
        cafe_repo: CafeRepository | None = None,
        membership_repo: MembershipRepository | None = None,
        stamp_repo: StampRepository | None = None,
        redemption_repo: RedemptionRepository | None = None,
        audit_repo: AuditRepository | None = None,
        wallet_provider: WalletProvider | None = None,
        wallet_service: WalletService | None = None,
    ) -> None:
        self.db = db
        self.cafe_repo = cafe_repo or CafeRepository(db)
        self.membership_repo = membership_repo or MembershipRepository(db)
        self.stamp_repo = stamp_repo or StampRepository(db)
        self.redemption_repo = redemption_repo or RedemptionRepository(db)
        self.audit_repo = audit_repo or AuditRepository(db)
        self.wallet_provider = wallet_provider or get_wallet_provider("google_wallet")
        self.wallet_service = wallet_service or WalletService(db, membership_repo=self.membership_repo, provider=self.wallet_provider)

    def _assert_tenant(self, actor: Staff, target_cafe_id: str) -> None:
        if actor.role == StaffRole.admin:
            return
        if actor.cafe_id != target_cafe_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: this member belongs to a different café.",
            )

    def _card_response(self, membership: Membership, already_member: bool = False) -> CardResponse:
        cafe = membership.cafe
        customer = membership.customer
        wallet_mode = "google_wallet_live" if (settings.GOOGLE_WALLET_ISSUER_ID and settings.GOOGLE_WALLET_SERVICE_ACCOUNT_JSON) else "google_wallet_sandbox"
        web_card_url = f"{settings.PUBLIC_WEB_URL.rstrip('/')}/card/{membership.card_token}"
        try:
            save_url = self.wallet_provider.create_pass(membership, cafe).save_url
        except WalletUnavailableError:
            save_url = f"{web_card_url}?wallet=retry"
        return CardResponse(
            membership_id=membership.id,
            card_token=membership.card_token,
            cafe_id=cafe.id,
            cafe_name=cafe.name,
            cafe_slug=cafe.slug,
            cafe_address=cafe.address,
            brand_color=cafe.brand_color,
            customer_name=customer.name,
            customer_phone_masked=mask_phone(customer.phone),
            status=membership.status.value,
            stamp_balance=membership.stamp_balance,
            stamps_required=cafe.stamps_required,
            reward=cafe.reward,
            reward_available=membership.stamp_balance >= cafe.stamps_required,
            lifetime_stamps=membership.lifetime_stamps,
            lifetime_redemptions=membership.lifetime_redemptions,
            marketing_consent=membership.marketing_consent,
            nearby_consent=membership.nearby_consent,
            opted_out_at=membership.opted_out_at,
            wallet_sync_status=membership.wallet_sync_status.value,
            wallet_object_id=membership.wallet_object_id,
            wallet_last_error=membership.wallet_last_error,
            wallet_retry_count=membership.wallet_retry_count,
            last_visit_at=membership.last_visit_at,
            created_at=membership.created_at,
            save_to_wallet_url=save_url,
            web_card_url=web_card_url,
            wallet_mode=wallet_mode,
            already_member=already_member,
        )

    def join_cafe(self, cafe_identifier: str, payload: JoinCafeRequest, *, ip_address: str | None = None) -> CardResponse:
        # Rate limit public join endpoint (Section 11)
        rl_key = f"join:{cafe_identifier}:{ip_address or 'unknown'}"
        allowed, retry_after = rate_limiter.check(rl_key, limit=settings.JOIN_RATE_LIMIT_PER_MINUTE, window_seconds=60)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many join requests. Please wait {retry_after}s.",
                headers={"Retry-After": str(retry_after)},
            )

        cafe = self.cafe_repo.get_by_id_or_slug(cafe_identifier)
        if cafe is None or not cafe.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Café not found or inactive.")

        try:
            normalized_phone = normalize_phone(payload.phone)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

        customer = self.membership_repo.get_customer_by_phone(normalized_phone)
        if customer is None:
            customer = Customer(
                name=payload.name.strip(),
                phone=normalized_phone,
                email=str(payload.email).lower().strip() if payload.email else None,
                birth_day_month=payload.birth_day_month,
            )
            self.membership_repo.add_customer(customer)
        else:
            existing_membership = self.membership_repo.get_by_cafe_and_customer(cafe.id, customer.id)
            if existing_membership is not None:
                # Use case p.5: "Already a member: resend card"
                return self._card_response(existing_membership, already_member=True)

        membership = Membership(
            cafe_id=cafe.id,
            customer_id=customer.id,
            card_token=generate_card_token(),
            status=MembershipStatus.enrolled,
            stamp_balance=0,
            marketing_consent=payload.marketing_consent,
            nearby_consent=payload.nearby_consent,
            consent_updated_at=datetime.now(timezone.utc),
            wallet_sync_status=WalletSyncStatus.pending,
        )
        self.membership_repo.save(membership)

        job = self.wallet_service.enqueue(
            cafe_id=cafe.id,
            membership_id=membership.id,
            operation="create_pass",
            payload={"card_token": membership.card_token},
        )
        self.audit_repo.record(
            cafe_id=cafe.id,
            actor_staff_id=None,
            actor_label=f"customer:{mask_phone(normalized_phone)}",
            action="membership.enrolled",
            entity_type="membership",
            entity_id=membership.id,
            details={"marketing_consent": payload.marketing_consent, "nearby_consent": payload.nearby_consent},
            ip_address=ip_address,
        )
        self.db.commit()

        # Attempt immediate pass sync; if wallet is unavailable, job stays queued for retry.
        self.wallet_service.dispatch_job(job)
        self.db.commit()
        refreshed = self.membership_repo.get_by_id(membership.id)
        return self._card_response(refreshed or membership, already_member=False)

    def get_card(self, card_token: str) -> CardResponse:
        membership = self.membership_repo.get_by_token(card_token.strip())
        if membership is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Loyalty card not found.")
        return self._card_response(membership)

    def get_wallet_link(self, card_token: str) -> WalletLinkResponse:
        membership = self.membership_repo.get_by_token(card_token.strip())
        if membership is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Loyalty card not found.")
        try:
            res = self.wallet_provider.create_pass(membership, membership.cafe)
        except WalletUnavailableError as exc:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
        return WalletLinkResponse(
            mode="google_wallet_live" if res.mode == "google_wallet_live" else "google_wallet_sandbox",
            save_url=res.save_url,
            object_id=res.object_id,
            class_id=res.class_id,
            payload_preview=res.payload_preview,
            note=res.note,
        )

    def update_card_consent(self, card_token: str, marketing_consent: bool, nearby_consent: bool) -> CardResponse:
        membership = self.membership_repo.get_by_token(card_token.strip())
        if membership is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Loyalty card not found.")
        now = datetime.now(timezone.utc)
        membership.marketing_consent = marketing_consent
        membership.nearby_consent = nearby_consent
        membership.consent_updated_at = now
        membership.opted_out_at = None if (marketing_consent or nearby_consent) else now
        self.membership_repo.save(membership)
        self.audit_repo.record(
            cafe_id=membership.cafe_id,
            actor_staff_id=None,
            actor_label=f"card:{membership.card_token}",
            action="membership.consent_updated",
            entity_type="membership",
            entity_id=membership.id,
            details={"marketing_consent": marketing_consent, "nearby_consent": nearby_consent},
        )
        self.db.commit()
        return self._card_response(membership)

    def lookup_card(self, card_token: str, actor: Staff) -> ScanLookupResponse:
        membership = self.membership_repo.get_by_token(card_token.strip())
        if membership is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No loyalty card found for that code.")

        self._assert_tenant(actor, membership.cafe_id)
        cafe = membership.cafe
        now = datetime.now(timezone.utc)

        last_event = self.membership_repo.get_last_stamp_event(membership.id)
        cooldown_remaining = 0
        if last_event and cafe.cooldown_minutes > 0:
            elapsed = (now - ensure_utc(last_event.created_at)).total_seconds()
            cooldown_seconds = cafe.cooldown_minutes * 60
            if elapsed < cooldown_seconds:
                cooldown_remaining = int(cooldown_seconds - elapsed)

        stamps_today = self.membership_repo.count_stamps_since(membership.id, start_of_utc_day())
        reward_available = membership.stamp_balance >= cafe.stamps_required

        can_stamp = cooldown_remaining == 0 and stamps_today < cafe.daily_stamp_limit
        block_reason = None
        if cooldown_remaining > 0:
            block_reason = f"Cooldown active — wait {cooldown_remaining}s before adding another stamp."
        elif stamps_today >= cafe.daily_stamp_limit:
            block_reason = f"Daily limit reached ({stamps_today}/{cafe.daily_stamp_limit} stamps today)."

        return ScanLookupResponse(
            membership_id=membership.id,
            card_token=membership.card_token,
            customer_name=membership.customer.name,
            customer_phone_masked=mask_phone(membership.customer.phone),
            status=membership.status.value,
            stamp_balance=membership.stamp_balance,
            stamps_required=cafe.stamps_required,
            reward=cafe.reward,
            reward_available=reward_available,
            can_stamp=can_stamp,
            can_redeem=reward_available,
            cooldown_remaining_seconds=cooldown_remaining,
            stamps_today=stamps_today,
            daily_stamp_limit=cafe.daily_stamp_limit,
            block_reason=block_reason,
            last_visit_at=membership.last_visit_at,
            wallet_sync_status=membership.wallet_sync_status.value,
            wallet_retry_count=membership.wallet_retry_count,
            recent_events=self.membership_repo.get_recent_activity(membership.id, limit=6),
        )

    def add_stamp(
        self,
        *,
        card_token: str,
        actor: Staff,
        idempotency_key: str,
        source: str = "scanner",
        ip_address: str | None = None,
    ) -> StampActionResponse:
        """Matches sequence diagram p.10 & class diagram p.7 (+add_stamp())."""
        started = time.perf_counter()
        token = card_token.strip()
        idem_key = idempotency_key.strip()
        if not idem_key:
            raise HTTPException(status_code=400, detail="Idempotency key is required.")

        wallet_job = None
        with transaction_lock(self.db):
            # Idempotency check FIRST (Test T1: retried request never adds a second stamp)
            existing_event = self.stamp_repo.get_by_idempotency_key(idem_key)
            if existing_event is not None:
                membership = self.membership_repo.get_by_id(existing_event.membership_id)
                if membership is None:
                    raise HTTPException(status_code=404, detail="Membership not found.")
                self._assert_tenant(actor, membership.cafe_id)
                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                return StampActionResponse(
                    id=existing_event.id,
                    membership_id=membership.id,
                    card_token=membership.card_token,
                    customer_name=membership.customer.name,
                    stamp_balance=membership.stamp_balance,
                    stamps_required=membership.cafe.stamps_required,
                    status=membership.status.value,
                    reward_available=membership.stamp_balance >= membership.cafe.stamps_required,
                    idempotent_replay=True,
                    wallet_sync_status=membership.wallet_sync_status.value,
                    wallet_error=membership.wallet_last_error,
                    latency_ms=elapsed_ms,
                    created_at=existing_event.created_at,
                )

            membership = self.membership_repo.get_for_update_by_token(token)
            if membership is None:
                raise HTTPException(status_code=404, detail="Loyalty card not found.")

            self._assert_tenant(actor, membership.cafe_id)
            cafe = membership.cafe
            now = datetime.now(timezone.utc)

            # Anti-fraud check 1: cooldown
            last_event = self.membership_repo.get_last_stamp_event(membership.id)
            if last_event and cafe.cooldown_minutes > 0:
                elapsed = (now - ensure_utc(last_event.created_at)).total_seconds()
                cooldown_seconds = cafe.cooldown_minutes * 60
                if elapsed < cooldown_seconds:
                    remaining = max(1, int(cooldown_seconds - elapsed))
                    self.audit_repo.record(
                        cafe_id=cafe.id,
                        actor_staff_id=actor.id,
                        actor_label=actor.email,
                        action="stamp.rejected_cooldown",
                        entity_type="membership",
                        entity_id=membership.id,
                        details={"retry_after_seconds": remaining},
                        ip_address=ip_address,
                    )
                    self.db.commit()
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Cooldown active: wait {remaining}s before adding another stamp.",
                        headers={"Retry-After": str(remaining)},
                    )

            # Anti-fraud check 2: daily limit
            stamps_today = self.membership_repo.count_stamps_since(membership.id, start_of_utc_day())
            if stamps_today >= cafe.daily_stamp_limit:
                self.audit_repo.record(
                    cafe_id=cafe.id,
                    actor_staff_id=actor.id,
                    actor_label=actor.email,
                    action="stamp.rejected_daily_limit",
                    entity_type="membership",
                    entity_id=membership.id,
                    details={"stamps_today": stamps_today, "daily_limit": cafe.daily_stamp_limit},
                    ip_address=ip_address,
                )
                self.db.commit()
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Daily stamp limit reached ({cafe.daily_stamp_limit} per day).",
                )

            event = StampEvent(
                cafe_id=cafe.id,
                membership_id=membership.id,
                staff_id=actor.id,
                idempotency_key=idem_key,
                source=source,
                created_at=now,
            )
            try:
                self.stamp_repo.add_event(event)
            except IntegrityError:
                self.db.rollback()
                replay = self.stamp_repo.get_by_idempotency_key(idem_key)
                if replay:
                    m = self.membership_repo.get_by_id(replay.membership_id)
                    if m:
                        self._assert_tenant(actor, m.cafe_id)
                        return StampActionResponse(
                            id=replay.id,
                            membership_id=m.id,
                            card_token=m.card_token,
                            customer_name=m.customer.name,
                            stamp_balance=m.stamp_balance,
                            stamps_required=m.cafe.stamps_required,
                            status=m.status.value,
                            reward_available=m.stamp_balance >= m.cafe.stamps_required,
                            idempotent_replay=True,
                            wallet_sync_status=m.wallet_sync_status.value,
                            wallet_error=m.wallet_last_error,
                            latency_ms=round((time.perf_counter() - started) * 1000, 2),
                            created_at=replay.created_at,
                        )
                raise

            membership.stamp_balance += 1
            membership.lifetime_stamps += 1
            membership.last_visit_at = now
            membership.status = compute_membership_status(
                membership.stamp_balance, cafe.stamps_required, has_visited=True
            )
            membership.wallet_sync_status = WalletSyncStatus.pending
            self.membership_repo.save(membership)

            wallet_job = self.wallet_service.enqueue(
                cafe_id=cafe.id,
                membership_id=membership.id,
                operation="update_pass",
                payload={"stamp_balance": membership.stamp_balance, "reason": "stamp_added"},
            )
            self.audit_repo.record(
                cafe_id=cafe.id,
                actor_staff_id=actor.id,
                actor_label=actor.email,
                action="stamp.added",
                entity_type="stamp_event",
                entity_id=event.id,
                details={
                    "membership_id": membership.id,
                    "new_balance": membership.stamp_balance,
                    "idempotency_key": idem_key,
                },
                ip_address=ip_address,
            )
            self.db.commit()

        # Background wallet update (Test T5: stamp stays saved even if wallet fails!)
        wallet_error = None
        if wallet_job is not None:
            _ok, wallet_error = self.wallet_service.dispatch_job(wallet_job)
            self.db.commit()
            membership = self.membership_repo.get_by_id(membership.id) or membership

        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return StampActionResponse(
            id=event.id,
            membership_id=membership.id,
            card_token=membership.card_token,
            customer_name=membership.customer.name,
            stamp_balance=membership.stamp_balance,
            stamps_required=cafe.stamps_required,
            status=membership.status.value,
            reward_available=membership.stamp_balance >= cafe.stamps_required,
            idempotent_replay=False,
            wallet_sync_status=membership.wallet_sync_status.value,
            wallet_error=wallet_error,
            latency_ms=elapsed_ms,
            created_at=event.created_at,
        )

    def redeem(
        self,
        *,
        card_token: str,
        actor: Staff,
        idempotency_key: str,
        customer_name_confirmed: bool = True,
        ip_address: str | None = None,
    ) -> RedeemActionResponse:
        """Matches class diagram p.7 (+redeem()) & guarantees T2 (atomic single redemption)."""
        started = time.perf_counter()
        token = card_token.strip()
        idem_key = idempotency_key.strip()
        if not idem_key:
            raise HTTPException(status_code=400, detail="Idempotency key is required.")

        # Rate limit redemptions per card token (Section 14: Copied card control)
        allowed, retry_after = rate_limiter.check(
            f"redeem:{token}", limit=settings.REDEMPTION_RATE_LIMIT_PER_MINUTE, window_seconds=60
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many redemption attempts for this card. Wait {retry_after}s.",
                headers={"Retry-After": str(retry_after)},
            )

        wallet_job = None
        with transaction_lock(self.db):
            existing = self.redemption_repo.get_by_idempotency_key(idem_key)
            if existing is not None:
                membership = self.membership_repo.get_by_id(existing.membership_id)
                if membership is None:
                    raise HTTPException(status_code=404, detail="Membership not found.")
                self._assert_tenant(actor, membership.cafe_id)
                return RedeemActionResponse(
                    id=existing.id,
                    membership_id=membership.id,
                    card_token=membership.card_token,
                    customer_name=membership.customer.name,
                    stamps_spent=existing.stamps_spent,
                    reward_label=existing.reward_label,
                    stamp_balance=membership.stamp_balance,
                    stamps_required=membership.cafe.stamps_required,
                    status=membership.status.value,
                    idempotent_replay=True,
                    wallet_sync_status=membership.wallet_sync_status.value,
                    wallet_error=membership.wallet_last_error,
                    latency_ms=round((time.perf_counter() - started) * 1000, 2),
                    redeemed_at=existing.redeemed_at,
                )

            membership = self.membership_repo.get_for_update_by_token(token)
            if membership is None:
                raise HTTPException(status_code=404, detail="Loyalty card not found.")

            self._assert_tenant(actor, membership.cafe_id)
            cafe = membership.cafe

            if membership.stamp_balance < cafe.stamps_required:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Not enough stamps to redeem ({membership.stamp_balance}/{cafe.stamps_required}).",
                )

            now = datetime.now(timezone.utc)
            redemption = Redemption(
                cafe_id=cafe.id,
                membership_id=membership.id,
                staff_id=actor.id,
                idempotency_key=idem_key,
                stamps_spent=cafe.stamps_required,
                reward_label=cafe.reward,
                customer_name_confirmed=customer_name_confirmed,
                redeemed_at=now,
            )
            self.redemption_repo.add(redemption)

            membership.stamp_balance -= cafe.stamps_required
            membership.lifetime_redemptions += 1
            membership.last_visit_at = now
            membership.status = compute_membership_status(
                membership.stamp_balance, cafe.stamps_required, just_redeemed=True, has_visited=True
            )
            membership.wallet_sync_status = WalletSyncStatus.pending
            self.membership_repo.save(membership)

            wallet_job = self.wallet_service.enqueue(
                cafe_id=cafe.id,
                membership_id=membership.id,
                operation="update_pass",
                payload={"stamp_balance": membership.stamp_balance, "reason": "reward_redeemed"},
            )
            self.audit_repo.record(
                cafe_id=cafe.id,
                actor_staff_id=actor.id,
                actor_label=actor.email,
                action="reward.redeemed",
                entity_type="redemption",
                entity_id=redemption.id,
                details={
                    "membership_id": membership.id,
                    "stamps_spent": cafe.stamps_required,
                    "reward": cafe.reward,
                    "remaining_balance": membership.stamp_balance,
                    "name_confirmed": customer_name_confirmed,
                },
                ip_address=ip_address,
            )
            self.db.commit()

        wallet_error = None
        if wallet_job is not None:
            _ok, wallet_error = self.wallet_service.dispatch_job(wallet_job)
            self.db.commit()
            membership = self.membership_repo.get_by_id(membership.id) or membership

        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return RedeemActionResponse(
            id=redemption.id,
            membership_id=membership.id,
            card_token=membership.card_token,
            customer_name=membership.customer.name,
            stamps_spent=redemption.stamps_spent,
            reward_label=redemption.reward_label,
            stamp_balance=membership.stamp_balance,
            stamps_required=cafe.stamps_required,
            status=membership.status.value,
            idempotent_replay=False,
            wallet_sync_status=membership.wallet_sync_status.value,
            wallet_error=wallet_error,
            latency_ms=elapsed_ms,
            redeemed_at=redemption.redeemed_at,
        )

    def delete_membership(self, membership_id: str, actor: Staff, ip_address: str | None = None) -> dict:
        membership = self.membership_repo.get_by_id(membership_id)
        if membership is None:
            raise HTTPException(status_code=404, detail="Membership not found.")
        self._assert_tenant(actor, membership.cafe_id)
        cafe_id = membership.cafe_id
        self.audit_repo.record(
            cafe_id=cafe_id,
            actor_staff_id=actor.id,
            actor_label=actor.email,
            action="membership.deleted",
            entity_type="membership",
            entity_id=membership_id,
            details={"reason": "privacy_deletion_request"},
            ip_address=ip_address,
        )
        self.membership_repo.delete(membership)
        self.db.commit()
        return {"deleted": True, "membership_id": membership_id}

    def delete_card_self_service(self, card_token: str, ip_address: str | None = None) -> dict:
        membership = self.membership_repo.get_by_token(card_token.strip())
        if membership is None:
            raise HTTPException(status_code=404, detail="Loyalty card not found.")
        cafe_id = membership.cafe_id
        membership_id = membership.id
        self.audit_repo.record(
            cafe_id=cafe_id,
            actor_staff_id=None,
            actor_label=f"card:{card_token}",
            action="membership.self_deleted",
            entity_type="membership",
            entity_id=membership_id,
            details={"reason": "customer_self_service_deletion"},
            ip_address=ip_address,
        )
        self.membership_repo.delete(membership)
        self.db.commit()
        return {"deleted": True, "membership_id": membership_id}
