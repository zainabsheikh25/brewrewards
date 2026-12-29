"""Digital Doppelganger Trap, attached to the owner sign-in (same rules as the original project)."""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import Float, Integer, String, Text, delete, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from user_agents import parse

from app import doppel_scan
from app.config import get_settings
from app.database import Base, SessionLocal, get_db
from app.deps import require_owner_or_above
from app.models import Staff, StaffRole
from app.schemas import LoginRequest, TokenResponse, UserSummary
from app.security import decode_token, verify_password
from app.services.auth_service import AuthService

settings = get_settings()
router = APIRouter(prefix="/doppel", tags=["Doppelganger"])

RISK_WEIGHTS = {"failed_login": 20, "rapid_login_attempts": 25, "repeated_failures": 15,
                "automated_client": 15, "normal_login": -10}
THRESHOLD = 70
RAPID_WINDOW = 15
TITLES = {"failed_login": "Failed login", "repeated_failures": "Repeated failures",
          "rapid_login_attempts": "Rapid-fire attempts", "automated_client": "Automated client",
          "normal_login": "Valid login", "trapped": "Agent decision", "decoy_access": "Decoy opened"}


class DoppelEvent(Base):
    __tablename__ = "doppel_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor: Mapped[str] = mapped_column(String(16), index=True)
    email: Mapped[str] = mapped_column(String(255))
    cafe_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    ts: Mapped[float] = mapped_column(Float)
    code: Mapped[str] = mapped_column(String(30))
    points: Mapped[int] = mapped_column(Integer)
    detail: Mapped[str] = mapped_column(Text)
    fingerprint: Mapped[str] = mapped_column(Text)
    known_user: Mapped[int] = mapped_column(Integer)


class DoppelScan(Base):
    __tablename__ = "doppel_scans"
    actor: Mapped[str] = mapped_column(String(16), primary_key=True)
    result: Mapped[str] = mapped_column(Text)


def _fingerprint(request: Request) -> dict:
    ua = request.headers.get("user-agent", "Unknown")
    info = parse(ua)
    ip = request.client.host if request.client else "unknown"
    if os.environ.get("VERCEL"):  # behind Vercel's proxy the visitor's IP is in this header
        ip = request.headers.get("x-forwarded-for", ip).split(",")[0].strip()
    return {"ip": ip, "user_agent": ua[:300],
            "browser": f"{info.browser.family} {info.browser.version_string}",
            "os": f"{info.os.family} {info.os.version_string}", "device": info.device.family,
            "is_bot": info.is_bot, "language": request.headers.get("accept-language", "Unknown")[:80]}


def _events(db: Session, actor: str) -> list[DoppelEvent]:
    return list(db.scalars(select(DoppelEvent).where(DoppelEvent.actor == actor).order_by(DoppelEvent.id)))


def _save_scan(actor: str, result: dict) -> None:
    with SessionLocal() as db:
        db.merge(DoppelScan(actor=actor, result=json.dumps(result)))
        db.commit()


def start_scan(actor: str, ip: str) -> None:
    result = doppel_scan.prepare(ip)
    _save_scan(actor, result)
    if result["status"] == "running":
        threading.Thread(target=lambda: _save_scan(actor, doppel_scan.run(result)), daemon=True).start()


def _decoy_response(email: str, actor: str) -> TokenResponse:
    exp = datetime.now(timezone.utc) + timedelta(hours=2)
    token = jwt.encode({"sub": actor, "type": "decoy", "exp": exp},
                       settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    user = UserSummary(id="decoy", name="Owner", email=email, role="owner", cafe_id="doppelganger",
                       cafe_name="Doppelganger", cafe_slug="doppelganger", is_active=True, last_login_at=None)
    return TokenResponse(access_token=token, refresh_token="decoy-session-token", expires_in=7200, user=user)


def guarded_login(db: Session, payload: LoginRequest, request: Request) -> TokenResponse:
    """Wraps the normal login. Only owner accounts and unknown emails are watched."""
    auth = AuthService(db)
    ip = request.client.host if request.client else None
    staff = auth.staff_repo.get_by_email(payload.email)
    if staff is not None and staff.role != StaffRole.owner:
        return auth.login(payload, ip_address=ip)

    email = payload.email.lower()
    fp = _fingerprint(request)
    actor = hashlib.sha256(f"{email}|{fp['ip']}|{fp['user_agent']}".encode()).hexdigest()[:16]
    past = _events(db, actor)
    if any(e.code == "trapped" for e in past):
        return _decoy_response(email, actor)

    cafe_id = staff.cafe_id if staff else None
    known = int(staff is not None)
    score = sum(e.points for e in past)

    def add(code: str, detail: str, points: int | None = None) -> None:
        nonlocal score
        points = RISK_WEIGHTS.get(code, 0) if points is None else points
        score += points
        db.add(DoppelEvent(actor=actor, email=email, cafe_id=cafe_id, ts=time.time(), code=code,
                           points=points, detail=detail, fingerprint=json.dumps(fp), known_user=known))

    try:
        response = auth.login(payload, ip_address=ip)
    except HTTPException as exc:
        # 429 means the account or IP is already locked: still a hostile attempt.
        wrong = exc.status_code == 401 or (
            exc.status_code == 429 and (staff is None or not verify_password(payload.password, staff.password_hash)))
        if not wrong:
            raise
        fails = [e for e in past if e.code == "failed_login"]
        add("failed_login", "Login attempt with invalid credentials")
        if fails:
            add("repeated_failures", f"{len(fails) + 1} failed logins so far")
            gap = time.time() - fails[-1].ts
            if gap <= RAPID_WINDOW:
                add("rapid_login_attempts", f"Failed again only {gap:.0f}s after the previous attempt")
        if fp["is_bot"]:
            add("automated_client", "User-Agent flagged as a bot")
        if score < THRESHOLD:
            db.commit()
            raise
        add("trapped", f"Threshold crossed at score {score}: redirected to the decoy board", 0)
        db.commit()
        start_scan(actor, fp["ip"])
        return _decoy_response(email, actor)

    add("normal_login", "Correct credentials (lowers risk)", max(-score, RISK_WEIGHTS["normal_login"]))
    db.commit()
    return response


@router.post("/touch")
def touch(body: dict, authorization: str = Header(default=""), db: Session = Depends(get_db)):
    """The decoy board reports what the intruder opens."""
    try:
        actor = decode_token(authorization.removeprefix("Bearer "), expected_type="decoy")["sub"]
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid session.")
    past = _events(db, actor)
    section = str(body.get("section", ""))[:60]
    if past and section and len(past) < 200:
        last = past[-1]
        db.add(DoppelEvent(actor=actor, email=last.email, cafe_id=last.cafe_id, ts=time.time(),
                           code="decoy_access", points=0, detail=section,
                           fingerprint=last.fingerprint, known_user=last.known_user))
        db.commit()
    return {"ok": True}


def _visible(user: Staff):
    if user.role == StaffRole.admin:
        return DoppelEvent.id > 0
    return or_(DoppelEvent.cafe_id == user.cafe_id, DoppelEvent.cafe_id.is_(None))


def _summary(events: list[DoppelEvent], score: int) -> dict:
    """Plain-language explanation built only from what was really observed."""
    fails = [e for e in events if e.code == "failed_login"]
    trap = next(e for e in events if e.code == "trapped")
    codes = {e.code for e in events}
    fp = json.loads(events[0].fingerprint)
    text = [f"The agent saw {len(fails)} failed login attempt(s) for '{events[0].email}' "
            f"within {max(0, trap.ts - fails[0].ts):.0f} seconds."]
    if "rapid_login_attempts" in codes:
        text.append("They came in rapid succession, a pattern typical of password guessing.")
    text.append("The email belongs to a real owner account, but the password was wrong."
                if events[0].known_user else
                "The email is not a registered account, which points to guessing or account enumeration.")
    text.append(f"The risk score reached {score} and crossed the threshold of {THRESHOLD}, so the agent "
                "moved the session into the decoy board on its own.")
    opened = sorted({e.detail for e in events if e.code == "decoy_access"})
    text.append(f"Inside the decoy they opened: {', '.join(opened)}. All of it is dummy data."
                if opened else "Nothing inside the decoy has been opened yet.")
    indicators = []
    for code in ("failed_login", "rapid_login_attempts", "repeated_failures", "automated_client"):
        points = sum(e.points for e in events if e.code == code)
        if points:
            indicators.append({"title": TITLES[code], "points": points})
    recs = [f"Watch or block {fp['ip']}.", "Keep the activity log as evidence.",
            "Check the Penetration section to see which services the source machine exposes."]
    if events[0].known_user:
        recs.insert(1, f"Change the password of '{events[0].email}'.")
    return {"narrative": " ".join(text), "indicators": indicators, "recommendations": recs}


@router.get("/report")
def report(user: Staff = Depends(require_owner_or_above), db: Session = Depends(get_db)):
    rows = list(db.scalars(select(DoppelEvent).where(_visible(user)).order_by(DoppelEvent.id)))
    grouped: dict[str, list[DoppelEvent]] = {}
    for e in rows:
        grouped.setdefault(e.actor, []).append(e)
    actors = []
    for actor, events in grouped.items():
        score = sum(e.points for e in events)
        trapped = any(e.code == "trapped" for e in events)
        scan = db.get(DoppelScan, actor)
        actors.append({"actor": actor, "email": events[0].email, "score": score, "trapped": trapped,
                       "fingerprint": json.loads(events[0].fingerprint),
                       "summary": _summary(events, score) if trapped else None,
                       "scan": json.loads(scan.result) if scan else None})
    log = [{"id": e.id, "ts": e.ts, "email": e.email, "action": TITLES.get(e.code, e.code),
            "detail": e.detail, "points": e.points} for e in reversed(rows[-100:])]
    return {"threshold": THRESHOLD, "actors": actors[::-1], "log": log}


@router.post("/scan/{actor}")
def rescan(actor: str, user: Staff = Depends(require_owner_or_above), db: Session = Depends(get_db)):
    event = db.scalar(select(DoppelEvent).where(DoppelEvent.actor == actor, DoppelEvent.code == "trapped", _visible(user)))
    if event is None:
        raise HTTPException(404, "No trapped intruder with that id.")
    start_scan(actor, json.loads(event.fingerprint)["ip"])
    return {"ok": True}


@router.post("/reset")
def reset(user: Staff = Depends(require_owner_or_above), db: Session = Depends(get_db)):
    ids = list(db.scalars(select(DoppelEvent.actor).where(_visible(user)).distinct()))
    db.execute(delete(DoppelScan).where(DoppelScan.actor.in_(ids)))
    db.execute(delete(DoppelEvent).where(DoppelEvent.actor.in_(ids)))
    db.commit()
    return {"ok": True}
