from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from tests.conftest import login_token


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_t1_idempotent_stamp_sent_twice(client):
    """T1: Same stamp request sent twice -> only one stamp saved."""
    staff_token = login_token(client, "staff@cedarsteam.cafe", "Staff@1234")
    card_token = "BR-CEDAR-SANA09"  # starts at 0 stamps

    headers = {**_auth(staff_token), "Idempotency-Key": "t1-same-key-001"}
    r1 = client.post("/stamps", json={"card_token": card_token}, headers=headers)
    r2 = client.post("/stamps", json={"card_token": card_token}, headers=headers)

    assert r1.status_code == 200, r1.text
    assert r2.status_code == 200, r2.text
    assert r1.json()["stamp_balance"] == 1
    assert r1.json()["idempotent_replay"] is False
    assert r2.json()["stamp_balance"] == 1
    assert r2.json()["idempotent_replay"] is True
    assert r1.json()["id"] == r2.json()["id"]

    card = client.get(f"/cards/{card_token}").json()
    assert card["stamp_balance"] == 1
    assert card["status"] == "collecting"


def test_t2_simultaneous_redemptions_only_one_succeeds(client):
    """T2: Two simultaneous redemptions -> only one succeeds."""
    staff_token = login_token(client, "staff@cedarsteam.cafe", "Staff@1234")
    card_token = "BR-CEDAR-ZARA01"  # seeded at 8/8 stamps (reward_earned)

    def attempt_redeem(i: int):
        return client.post(
            "/redemptions",
            json={"card_token": card_token, "idempotency_key": f"t2-concurrent-{i}"},
            headers=_auth(staff_token),
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt_redeem, [1, 2]))

    statuses = sorted(r.status_code for r in results)
    assert statuses == [200, 409], [(r.status_code, r.text) for r in results]

    card = client.get(f"/cards/{card_token}").json()
    assert card["stamp_balance"] == 0
    assert card["status"] == "redeemed"
    assert card["lifetime_redemptions"] == 2


def test_t3_cross_cafe_isolation_denied(client):
    """T3: Staff opens another café's member -> access denied (403)."""
    cedar_staff = login_token(client, "staff@cedarsteam.cafe", "Staff@1234")
    kumo_card = "BR-KUMO-MEHAK1"

    lookup = client.post("/scans/lookup", json={"card_token": kumo_card}, headers=_auth(cedar_staff))
    assert lookup.status_code == 403

    stamp = client.post(
        "/stamps",
        json={"card_token": kumo_card, "idempotency_key": "t3-attack"},
        headers=_auth(cedar_staff),
    )
    assert stamp.status_code == 403

    cedar_owner = login_token(client, "owner@cedarsteam.cafe", "Owner@1234")
    cross_analytics = client.get("/cafes/kumo-matcha-bar/analytics", headers=_auth(cedar_owner))
    assert cross_analytics.status_code == 403


def test_t4_and_t6_reminders_once_per_week_and_consent_only(client):
    """T4: Reminder job runs twice in a week -> one message sent.
    T6: Member without consent is inactive -> no message sent.
    """
    owner_token = login_token(client, "owner@cedarsteam.cafe", "Owner@1234")

    run1 = client.post("/cafes/cedar-and-steam/reminders/run", headers=_auth(owner_token))
    assert run1.status_code == 200, run1.text
    d1 = run1.json()
    # Seeded inactive members: Usman, Taimoor, Sana (enrolled 37d ago, never visited) have consent=True;
    # Ayesha and Maha have consent=False.
    assert d1["sent"] == 3
    assert d1["skipped_no_consent"] == 2
    assert d1["skipped_cooldown"] == 0

    # Run a second time in the same ISO week -> 0 new messages!
    run2 = client.post("/cafes/cedar-and-steam/reminders/run", headers=_auth(owner_token))
    assert run2.status_code == 200
    d2 = run2.json()
    assert d2["sent"] == 0
    assert d2["skipped_cooldown"] == 3
    assert d2["skipped_no_consent"] == 2

    # Ensure Ayesha & Maha (no consent) have zero sent reminder messages
    messages = client.get("/cafes/cedar-and-steam/messages", headers=_auth(owner_token)).json()
    contents = " ".join(m["content"] for m in messages)
    assert "Ayesha" not in contents
    assert "Maha" not in contents


def test_t5_wallet_unavailable_saves_stamp_and_retries(client):
    """T5: Wallet service unavailable -> stamp saved, update queued & retried."""
    owner_token = login_token(client, "owner@cedarsteam.cafe", "Owner@1234")
    staff_token = login_token(client, "staff@cedarsteam.cafe", "Staff@1234")

    # Enable simulated Google Wallet outage
    patch_res = client.patch(
        "/cafes/cedar-and-steam/rules",
        json={"simulate_wallet_failure": True},
        headers=_auth(owner_token),
    )
    assert patch_res.status_code == 200

    # Add a stamp while wallet is down
    stamp_res = client.post(
        "/stamps",
        json={"card_token": "BR-CEDAR-SAAD08", "idempotency_key": "t5-wallet-down"},
        headers=_auth(staff_token),
    )
    assert stamp_res.status_code == 200
    body = stamp_res.json()
    assert body["stamp_balance"] == 2
    assert body["wallet_sync_status"] == "failed"
    assert body["wallet_error"] is not None

    outbox = client.get("/cafes/cedar-and-steam/wallet-outbox", headers=_auth(owner_token)).json()
    assert any(job["status"] == "failed" for job in outbox)

    # Restore wallet and trigger retry
    client.patch(
        "/cafes/cedar-and-steam/rules",
        json={"simulate_wallet_failure": False},
        headers=_auth(owner_token),
    )
    retry_res = client.post("/cafes/cedar-and-steam/wallet-outbox/retry", headers=_auth(owner_token))
    assert retry_res.status_code == 200
    assert retry_res.json()["succeeded"] >= 1

    card = client.get("/cards/BR-CEDAR-SAAD08").json()
    assert card["wallet_sync_status"] == "synced"
    assert card["stamp_balance"] == 2


def test_join_dedupe_returns_existing_card(client):
    """Use case p.5: already a member -> resend existing card instead of duplicating."""
    r1 = client.post(
        "/cafes/cedar-and-steam/join",
        json={
            "name": "Leila Khan",
            "username": "leila",
            "password": "secret123",
            "phone": "+92 301 555 8899",
            "marketing_consent": True,
            "nearby_consent": False,
        },
    )
    assert r1.status_code == 200, r1.text
    assert r1.json()["already_member"] is False
    token = r1.json()["card_token"]

    r2 = client.post(
        "/cafes/cedar-and-steam/join",
        json={
            "name": "Leila Khan",
            "username": "leila",
            "password": "secret123",
            "phone": "+923015558899",
            "marketing_consent": False,
        },
    )
    assert r2.status_code == 200
    assert r2.json()["already_member"] is True
    assert r2.json()["card_token"] == token


def test_cooldown_and_login_throttling(client):
    """Anti-fraud: cooldown blocks immediate second stamp; repeated bad logins lock account."""
    staff_token = login_token(client, "staff@cedarsteam.cafe", "Staff@1234")
    card_token = "BR-CEDAR-SANA09"

    r1 = client.post(
        "/stamps",
        json={"card_token": card_token, "idempotency_key": "cd-1"},
        headers=_auth(staff_token),
    )
    assert r1.status_code == 200

    r2 = client.post(
        "/stamps",
        json={"card_token": card_token, "idempotency_key": "cd-2"},
        headers=_auth(staff_token),
    )
    assert r2.status_code == 409
    assert "Cooldown" in r2.json()["detail"]

    # Login throttling: 5 wrong passwords lock account -> 429 on 6th attempt
    for _ in range(5):
        bad = client.post("/auth/login", json={"email": "staff@kumomatcha.cafe", "password": "wrong-password"})
        assert bad.status_code == 401
    locked = client.post("/auth/login", json={"email": "staff@kumomatcha.cafe", "password": "MatchaStaff@1234"})
    assert locked.status_code == 429


def test_owner_rules_recompute_status_and_admin_flow(client):
    owner_token = login_token(client, "owner@cedarsteam.cafe", "Owner@1234")
    # Lower target from 8 to 5 so Omar (5 stamps) becomes reward_earned
    patch_res = client.patch(
        "/cafes/cedar-and-steam/rules",
        json={"stamps_required": 5},
        headers=_auth(owner_token),
    )
    assert patch_res.status_code == 200
    omar_card = client.get("/cards/BR-CEDAR-OMAR02").json()
    assert omar_card["status"] == "reward_earned"
    assert omar_card["reward_available"] is True

    # CSV export works
    csv_res = client.get("/cafes/cedar-and-steam/analytics/export", headers=_auth(owner_token))
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "BR-CEDAR-OMAR02" in csv_res.text

    # Admin can create a new café with no code changes (scalability quality attribute)
    admin_token = login_token(client, "admin@brewrewards.app", "Admin@1234")
    create_res = client.post(
        "/admin/cafes",
        json={
            "name": "Linen Roasters",
            "slug": "linen-roasters",
            "address": "22 Park Road",
            "stamps_required": 7,
            "reward": "Free flat white",
            "tier": "pro",
            "owner_name": "Hira Asad",
            "owner_email": "owner@linenroasters.cafe",
            "owner_password": "Linen@1234",
        },
        headers=_auth(admin_token),
    )
    assert create_res.status_code == 201
    new_owner_token = login_token(client, "owner@linenroasters.cafe", "Linen@1234")
    dash = client.get("/cafes/linen-roasters/analytics", headers=_auth(new_owner_token))
    assert dash.status_code == 200


def test_consent_opt_out_and_deletion(client):
    join = client.post(
        "/cafes/cedar-and-steam/join",
        json={"name": "Privacy User", "username": "privacy", "password": "secret123", "phone": "+923099990000", "marketing_consent": True, "nearby_consent": True},
    )
    assert join.status_code == 200
    token = join.json()["card_token"]

    opt_out = client.patch(f"/cards/{token}/consent", json={"marketing_consent": False, "nearby_consent": False})
    assert opt_out.status_code == 200
    assert opt_out.json()["marketing_consent"] is False
    assert opt_out.json()["opted_out_at"] is not None

    deleted = client.delete(f"/cards/{token}")
    assert deleted.status_code == 200
    assert client.get(f"/cards/{token}").status_code == 404


def test_scan_confirmation_under_two_seconds(client):
    """Performance attribute: 95% of scans confirmed within 2 seconds."""
    staff_token = login_token(client, "staff@cedarsteam.cafe", "Staff@1234")
    owner_token = login_token(client, "owner@cedarsteam.cafe", "Owner@1234")
    # Set cooldown 0 and high daily limit for latency check
    client.patch(
        "/cafes/cedar-and-steam/rules",
        json={"cooldown_minutes": 0, "daily_stamp_limit": 50},
        headers=_auth(owner_token),
    )

    latencies = []
    for i in range(15):
        res = client.post(
            "/stamps",
            json={"card_token": "BR-CEDAR-HINA03", "idempotency_key": f"perf-{i}"},
            headers=_auth(staff_token),
        )
        assert res.status_code == 200
        latencies.append(res.json()["latency_ms"])

    latencies.sort()
    p95 = latencies[int(len(latencies) * 0.95) - 1]
    assert p95 < 2000, f"p95 latency too high: {p95}ms"


def test_join_password_creates_login_and_protects_card(client):
    body = {"name": "Hina", "phone": "+923001112223", "username": "hina", "password": "secret123"}
    assert client.post("/cafes/cedar-and-steam/join", json={**body, "password": ""}).status_code == 422
    assert client.post("/cafes/cedar-and-steam/join", json={**body, "phone": "abcdefgh"}).status_code == 422

    first = client.post("/cafes/cedar-and-steam/join", json=body)
    assert first.status_code == 200, first.text
    assert first.json()["customer_token"]

    wrong = client.post("/cafes/cedar-and-steam/join", json={**body, "password": "wrongpass1"})
    assert wrong.status_code == 401
    # same password joins a second caf\u00e9
    assert client.post("/cafes/kumo-matcha-bar/join", json=body).status_code == 200

    creds = {"phone": "+92 300 1112223", "username": "Hina", "password": "secret123"}
    login = client.post("/customer/login", json=creds)
    assert login.status_code == 200, login.text
    cards = client.get("/customer/cards", headers=_auth(login.json()["token"])).json()
    assert sum(1 for c in cards["cafes"] if c["token"]) == 2
    assert client.post("/customer/login", json={**creds, "username": "someone"}).status_code == 401
    assert client.post("/customer/login", json={**creds, "password": "nope12345"}).status_code == 401
    taken = {**body, "phone": "+923004445556"}
    assert client.post("/cafes/cedar-and-steam/join", json=taken).status_code == 409


def test_account_without_username_sets_it_on_first_login(client, test_db_session):
    from app.routers.customer import CustomerAccount

    body = {"name": "Old", "phone": "+923007770000", "username": "temp_name", "password": "secret123"}
    assert client.post("/cafes/cedar-and-steam/join", json=body).status_code == 200
    _, db = test_db_session
    account = db.query(CustomerAccount).filter_by(username="temp_name").one()
    account.username = body["phone"]
    db.commit()

    creds = {"phone": body["phone"], "username": "old_user", "password": "secret123"}
    assert client.post("/customer/login", json=creds).status_code == 200
    assert client.post("/customer/login", json={**creds, "username": "other"}).status_code == 401


def test_owner_cannot_reach_any_other_cafe_endpoint(client):
    token = login_token(client, "owner@cedarsteam.cafe", "Owner@1234")
    h = _auth(token)
    other = "kumo-matcha-bar"
    for path in ["analytics", "analytics/export", "settings", "members", "staff",
                 "audit-logs", "wallet-outbox", "messages"]:
        assert client.get(f"/cafes/{other}/{path}", headers=h).status_code == 403, path
    assert client.patch(f"/cafes/{other}/rules", json={"reward": "Hacked"}, headers=h).status_code == 403
    staff = {"name": "Intruder", "email": "x@example.com", "password": "password123"}
    assert client.post(f"/cafes/{other}/staff", json=staff, headers=h).status_code == 403
    for path in ["wallet-outbox/retry", "reminders/run"]:
        assert client.post(f"/cafes/{other}/{path}", headers=h).status_code == 403, path
    assert client.post(f"/cafes/{other}/nearby/trigger", json={}, headers=h).status_code == 403
    assert client.get("/admin/overview", headers=h).status_code == 403


def test_suspended_cafe_loses_existing_sessions(client):
    res = client.post("/auth/login", json={"email": "owner@cedarsteam.cafe", "password": "Owner@1234"}).json()
    admin = _auth(login_token(client, "admin@brewrewards.app", "Admin@1234"))
    cafe_id = res["user"]["cafe_id"]
    assert client.patch(f"/admin/cafes/{cafe_id}", json={"is_active": False}, headers=admin).status_code == 200
    owner = _auth(res["access_token"])
    assert client.get("/cafes/cedar-and-steam/analytics", headers=owner).status_code == 403
    assert client.post("/auth/refresh", json={"refresh_token": res["refresh_token"]}).status_code == 403
