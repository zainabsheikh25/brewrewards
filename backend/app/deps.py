from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Staff, StaffRole
from app.repositories.staff_repo import StaffRepository
from app.security import decode_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Staff:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid token.",
        )

    staff = StaffRepository(db).get_by_id(payload.get("sub", ""))
    if staff is None or not staff.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is no longer active.",
        )
    if staff.role != StaffRole.admin and staff.cafe is not None and not staff.cafe.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This café account is currently suspended.",
        )
    return staff


def require_roles(*allowed_roles: StaffRole):
    def _dep(user: Staff = Depends(get_current_user)) -> Staff:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return user
    return _dep


require_staff_or_above = require_roles(StaffRole.staff, StaffRole.owner, StaffRole.admin)
require_owner_or_above = require_roles(StaffRole.owner, StaffRole.admin)
require_admin = require_roles(StaffRole.admin)


def assert_cafe_access(user: Staff, cafe_id: str) -> None:
    if user.role == StaffRole.admin:
        return
    if user.cafe_id != cafe_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-café access denied.",
        )
