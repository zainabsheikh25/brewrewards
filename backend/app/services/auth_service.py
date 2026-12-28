from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Cafe, Staff, StaffRole
from app.repositories.audit_repo import AuditRepository
from app.repositories.cafe_repo import CafeRepository
from app.repositories.staff_repo import StaffRepository
from app.schemas import LoginRequest, TokenResponse, UserSummary
from app.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    ensure_utc,
    hash_password,
    rate_limiter,
    verify_password,
)

settings = get_settings()


class AuthService:
    def __init__(
        self,
        db: Session,
        staff_repo: StaffRepository | None = None,
        cafe_repo: CafeRepository | None = None,
        audit_repo: AuditRepository | None = None,
    ) -> None:
        self.db = db
        self.staff_repo = staff_repo or StaffRepository(db)
        self.cafe_repo = cafe_repo or CafeRepository(db)
        self.audit_repo = audit_repo or AuditRepository(db)

    def _to_summary(self, staff: Staff) -> UserSummary:
        cafe_name = None
        cafe_slug = None
        if staff.cafe_id:
            cafe = self.cafe_repo.get_by_id(staff.cafe_id)
            if cafe:
                cafe_name = cafe.name
                cafe_slug = cafe.slug
        return UserSummary(
            id=staff.id,
            name=staff.name,
            email=staff.email,
            role=staff.role.value,
            cafe_id=staff.cafe_id,
            cafe_name=cafe_name,
            cafe_slug=cafe_slug,
            is_active=staff.is_active,
            last_login_at=staff.last_login_at,
        )

    def login(self, payload: LoginRequest, *, ip_address: str | None = None) -> TokenResponse:
        # IP-based login throttling (Section 14)
        ip_key = f"login_ip:{ip_address or 'unknown'}"
        allowed, retry_after = rate_limiter.check(ip_key, limit=25, window_seconds=60)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many login attempts. Try again in {retry_after} seconds.",
                headers={"Retry-After": str(retry_after)},
            )

        staff = self.staff_repo.get_by_email(payload.email)
        now = datetime.now(timezone.utc)

        if staff is not None:
            locked_until = ensure_utc(staff.locked_until)
            if locked_until and locked_until > now:
                remaining = int((locked_until - now).total_seconds())
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Account temporarily locked due to repeated failed logins. Try again in {remaining}s.",
                    headers={"Retry-After": str(max(1, remaining))},
                )

        if staff is None or not verify_password(payload.password, staff.password_hash):
            if staff is not None:
                staff.failed_attempts = (staff.failed_attempts or 0) + 1
                if staff.failed_attempts >= settings.LOGIN_MAX_ATTEMPTS:
                    staff.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
                    staff.failed_attempts = 0
                self.staff_repo.save(staff)
                self.audit_repo.record(
                    cafe_id=staff.cafe_id,
                    actor_staff_id=staff.id,
                    actor_label=staff.email,
                    action="auth.login_failed",
                    entity_type="staff",
                    entity_id=staff.id,
                    ip_address=ip_address,
                )
                self.db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        if not staff.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account has been deactivated. Contact your café owner.",
            )

        if staff.cafe_id and staff.role != StaffRole.admin:
            cafe = self.cafe_repo.get_by_id(staff.cafe_id)
            if cafe and not cafe.is_active:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="This café account is currently suspended.",
                )

        staff.failed_attempts = 0
        staff.locked_until = None
        staff.last_login_at = now
        self.staff_repo.save(staff)
        self.audit_repo.record(
            cafe_id=staff.cafe_id,
            actor_staff_id=staff.id,
            actor_label=staff.email,
            action="auth.login_success",
            entity_type="staff",
            entity_id=staff.id,
            ip_address=ip_address,
        )
        self.db.commit()

        access_token, expires_in = create_access_token(
            staff_id=staff.id,
            role=staff.role.value,
            cafe_id=staff.cafe_id,
            email=staff.email,
        )
        refresh_token = create_refresh_token(staff_id=staff.id)
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=expires_in,
            user=self._to_summary(staff),
        )

    def refresh(self, refresh_token: str) -> TokenResponse:
        try:
            payload = decode_token(refresh_token, expected_type="refresh")
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token.",
            )

        staff = self.staff_repo.get_by_id(payload.get("sub", ""))
        if staff is None or not staff.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account unavailable.")
        if staff.role != StaffRole.admin and staff.cafe is not None and not staff.cafe.is_active:
            raise HTTPException(status_code=403, detail="This café account is currently suspended.")

        access_token, expires_in = create_access_token(
            staff_id=staff.id,
            role=staff.role.value,
            cafe_id=staff.cafe_id,
            email=staff.email,
        )
        new_refresh = create_refresh_token(staff_id=staff.id)
        return TokenResponse(
            access_token=access_token,
            refresh_token=new_refresh,
            expires_in=expires_in,
            user=self._to_summary(staff),
        )

    def create_staff_account(
        self,
        *,
        cafe_id: str,
        name: str,
        email: str,
        password: str,
        role: StaffRole,
        actor: Staff,
    ) -> UserSummary:
        if self.staff_repo.get_by_email(email):
            raise HTTPException(status_code=409, detail="An account with that email already exists.")
        staff = Staff(
            cafe_id=cafe_id,
            name=name.strip(),
            email=email.lower().strip(),
            role=role,
            password_hash=hash_password(password),
            is_active=True,
        )
        self.staff_repo.add(staff)
        self.audit_repo.record(
            cafe_id=cafe_id,
            actor_staff_id=actor.id,
            actor_label=actor.email,
            action="staff.created",
            entity_type="staff",
            entity_id=staff.id,
            details={"name": staff.name, "email": staff.email, "role": staff.role.value},
        )
        self.db.commit()
        return self._to_summary(staff)
