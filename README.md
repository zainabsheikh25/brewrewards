# BrewRewards

Smart, multi-tenant café loyalty and customer retention platform replacing paper stamp cards with digital web & Google Wallet passes.

Built from `BrewRewards_final_project_report.pdf` with a full pre-build gap analysis — see [GAP_ANALYSIS.md](./GAP_ANALYSIS.md) for every gap identified and resolved.

## Architecture

Modular monolith with three clean layers (`API routers → services → repositories`) and dependency injection:

- **Backend (`backend/`)**: FastAPI, SQLAlchemy 2.0, Argon2id (`argon2-cffi`), short-lived HS256 JWT + refresh rotation, PostgreSQL (Docker) / SQLite (instant local dev), transactional Wallet Outbox, Redis + Celery worker/beat.
- **Frontend (`frontend/`)**: Next.js 15 (App Router, TypeScript), smooth clean light-shaded CSS design system, Lucide icons, client-side QR rendering (`qrcode`), Recharts visualizations.
- **DevOps**: `docker-compose.yml`, multi-stage Dockerfiles, `.github/workflows/ci.yml`, `scripts/backup_db.sh` (AES-256 encrypted daily backups).

## Quick Start (Local — No Docker Required)

### 1. Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs  
Health check: http://localhost:8000/health

On first start, the database is automatically initialized and seeded with two isolated cafés (`Cedar & Steam` and `Kumo Matcha Bar`), staff/owner/admin accounts, sample members, visits, redemptions, and audit logs.

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:3000

## Quick Start (Full Stack with Docker Compose)

Runs **PostgreSQL 16 + Redis 7 + FastAPI + Celery Worker + Celery Beat + Next.js**:
```bash
docker compose up --build
```

## Demo Accounts

| Role | Email | Password | Café |
|------|-------|----------|------|
| Platform Admin | `admin@brewrewards.app` | `Admin@1234` | All cafés |
| Owner | `owner@cedarsteam.cafe` | `Owner@1234` | Cedar & Steam |
| Staff | `staff@cedarsteam.cafe` | `Staff@1234` | Cedar & Steam |
| Owner | `owner@kumomatcha.cafe` | `Matcha@1234` | Kumo Matcha Bar |
| Staff | `staff@kumomatcha.cafe` | `MatchaStaff@1234` | Kumo Matcha Bar |

## Sample Digital Cards

- `/join/cedar-and-steam` — Public QR onboarding form (< 1 min, separate consent)
- `/card/BR-CEDAR-ZARA01` — Zara Hussain (8/8 stamps, **Reward Ready**)
- `/card/BR-CEDAR-OMAR02` — Omar Siddiqui (5/8 stamps)
- `/card/BR-CEDAR-SANA09` — Sana Mir (0/8 stamps, enrolled)
- `/card/BR-KUMO-MEHAK1` — Kumo Matcha Bar member (use inside Cedar & Steam Scanner to test **T3 cross-café blocking**)

## Running Automated Tests

```bash
cd backend
pytest -v
```
Tests cover every item in the report's Testing Plan (page 14):
- **T1**: Same stamp request sent twice (`Idempotency-Key`) → one stamp saved
- **T2**: Two simultaneous redemptions → exactly one succeeds (`200` + `409`)
- **T3**: Staff accesses another café's member → denied (`403 Forbidden`)
- **T4**: Reminder job run twice in one ISO week → one message sent
- **T5**: Wallet service unavailable → stamp saved, outbox job queued & retried
- **T6**: Inactive member without consent → zero messages sent
- Plus duplicate phone join dedupe, cooldown enforcement, login lockout throttling, dynamic rule recomputation, CSV export, admin onboarding, privacy opt-out & deletion, and `< 2s` p95 latency verification.

## Google Wallet Configuration

By default, BrewRewards runs in **Google Wallet Sandbox mode** (generates structurally accurate LoyaltyObject JSON payloads and live preview cards). To enable live RS256 signed `pay.google.com/gp/v/save/<jwt>` links, set:
```env
GOOGLE_WALLET_ISSUER_ID=your_issuer_id
GOOGLE_WALLET_SERVICE_ACCOUNT_JSON='{"client_email": "...", "private_key": "..."}'
```
Apple Wallet is stubbed via `AppleWalletProvider` for Phase 2; iPhone guests immediately use the live Web Card at `/card/[token]`.
