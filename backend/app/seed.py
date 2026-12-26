from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    Cafe,
    Customer,
    Membership,
    MembershipStatus,
    MessageLog,
    MessageStatus,
    MessageType,
    Redemption,
    Staff,
    StaffRole,
    StampEvent,
    WalletSyncStatus,
)
from app.security import hash_password


def seed_demo_data(db: Session) -> bool:
    """Seed realistic pilot data for two cafés so every role & isolation test can be explored immediately."""
    existing = db.scalar(select(Cafe.id).limit(1))
    if existing is not None:
        return False

    now = datetime.now(timezone.utc)
    rng = random.Random(42)

    # 1. Two independent cafés (demonstrates strict multi-tenancy & T3 isolation)
    cafe_roast = Cafe(
        name="Cedar & Steam",
        slug="cedar-and-steam",
        description="Sunlit specialty roastery serving single-origin espresso, oat lattes, and morning cardamom buns.",
        address="14 Clifton Terrace, Gulberg",
        stamps_required=8,
        reward="Free handcrafted coffee",
        cooldown_minutes=5,
        daily_stamp_limit=4,
        inactivity_days=21,
        brand_color="#3E6254",
        latitude=31.5204,
        longitude=74.3587,
        nearby_message="Walking past Cedar & Steam? Drop in for your next stamp and a fresh pour-over.",
        wallet_class_id="3388000000022.brewrewards_cedar_and_steam",
        tier="pro",
        is_active=True,
    )
    cafe_matcha = Cafe(
        name="Kumo Matcha Bar",
        slug="kumo-matcha-bar",
        description="Minimalist tea counter focused on ceremonial matcha, hojicha tonics, and light pastries.",
        address="82 Lane 6, Zamzama",
        stamps_required=6,
        reward="Free iced ceremonial matcha",
        cooldown_minutes=10,
        daily_stamp_limit=3,
        inactivity_days=21,
        brand_color="#8A6B4F",
        latitude=24.8138,
        longitude=67.0299,
        nearby_message="Close to Kumo Matcha Bar — treat yourself to an iced latte today.",
        wallet_class_id="3388000000022.brewrewards_kumo_matcha_bar",
        tier="basic",
        is_active=True,
    )
    db.add_all([cafe_roast, cafe_matcha])
    db.flush()

    # 2. Accounts (Admin + Owners + Staff)
    admin = Staff(
        cafe_id=None,
        name="Noor Fatima",
        email="admin@brewrewards.app",
        role=StaffRole.admin,
        password_hash=hash_password("Admin@1234"),
    )
    owner_roast = Staff(
        cafe_id=cafe_roast.id,
        name="Amina Tariq",
        email="owner@cedarsteam.cafe",
        role=StaffRole.owner,
        password_hash=hash_password("Owner@1234"),
    )
    staff_roast = Staff(
        cafe_id=cafe_roast.id,
        name="Hamza Malik",
        email="staff@cedarsteam.cafe",
        role=StaffRole.staff,
        password_hash=hash_password("Staff@1234"),
    )
    owner_matcha = Staff(
        cafe_id=cafe_matcha.id,
        name="Sara Qureshi",
        email="owner@kumomatcha.cafe",
        role=StaffRole.owner,
        password_hash=hash_password("Matcha@1234"),
    )
    staff_matcha = Staff(
        cafe_id=cafe_matcha.id,
        name="Bilal Ahmed",
        email="staff@kumomatcha.cafe",
        role=StaffRole.staff,
        password_hash=hash_password("MatchaStaff@1234"),
    )
    db.add_all([admin, owner_roast, staff_roast, owner_matcha, staff_matcha])
    db.flush()

    # 3. Customers & Memberships for Cedar & Steam
    roast_profiles = [
        ("Zara Hussain", "+923001110101", "zara@example.com", "04-12", "BR-CEDAR-ZARA01", 8, True, True, 2, 16, 1),
        ("Omar Siddiqui", "+923001110102", "omar@example.com", "09-23", "BR-CEDAR-OMAR02", 5, True, False, 1, 13, 1),
        ("Hina Raza", "+923001110103", "hina@example.com", None, "BR-CEDAR-HINA03", 3, True, True, 4, 3, 0),
        ("Usman Farooq", "+923001110104", None, None, "BR-CEDAR-USMN04", 6, True, False, 26, 6, 0),  # Inactive WITH consent
        ("Ayesha Kamal", "+923001110105", "ayesha@example.com", "11-05", "BR-CEDAR-AYSH05", 2, False, False, 31, 2, 0),  # Inactive WITHOUT consent
        ("Danish Mahmood", "+923001110106", None, None, "BR-CEDAR-DNSH06", 7, True, True, 3, 15, 1),
        ("Maha Khalid", "+923001110107", "maha@example.com", "02-18", "BR-CEDAR-MAHA07", 4, False, False, 29, 4, 0),  # Inactive WITHOUT consent
        ("Saad Javed", "+923001110108", None, None, "BR-CEDAR-SAAD08", 1, True, False, 6, 1, 0),
        ("Sana Mir", "+923001110109", "sana@example.com", "07-09", "BR-CEDAR-SANA09", 0, True, True, None, 0, 0),
        ("Taimoor Ali", "+923001110110", None, None, "BR-CEDAR-TMOR10", 5, True, True, 24, 5, 0),  # Inactive WITH consent
    ]

    for idx, (name, phone, email, bday, token, balance, m_consent, n_consent, days_ago, lifetime_stamps, lifetime_redemptions) in enumerate(roast_profiles):
        customer = Customer(name=name, phone=phone, email=email, birth_day_month=bday, created_at=now - timedelta(days=45 - idx))
        db.add(customer)
        db.flush()

        last_visit = now - timedelta(days=days_ago) if days_ago is not None else None
        if balance >= cafe_roast.stamps_required:
            m_status = MembershipStatus.reward_earned
        elif balance > 0:
            m_status = MembershipStatus.collecting
        else:
            m_status = MembershipStatus.enrolled

        membership = Membership(
            cafe_id=cafe_roast.id,
            customer_id=customer.id,
            card_token=token,
            status=m_status,
            stamp_balance=balance,
            lifetime_stamps=lifetime_stamps,
            lifetime_redemptions=lifetime_redemptions,
            marketing_consent=m_consent,
            nearby_consent=n_consent,
            opted_out_at=None if (m_consent or n_consent) else now - timedelta(days=10),
            wallet_object_id=f"{cafe_roast.wallet_class_id}.{token.replace('-', '_')}",
            wallet_sync_status=WalletSyncStatus.synced,
            wallet_last_synced_at=last_visit or (now - timedelta(days=5)),
            last_visit_at=last_visit,
            created_at=now - timedelta(days=45 - idx),
        )
        db.add(membership)
        db.flush()

        # Spread realistic stamp events across the last 13 days for active members
        for s_i in range(min(lifetime_stamps, 8)):
            if days_ago is not None and days_ago > 20:
                ev_time = now - timedelta(days=days_ago + s_i * 2)
            else:
                ev_time = now - timedelta(days=max(days_ago or 1, rng.randint(0, 12)), hours=rng.randint(1, 10))
            db.add(
                StampEvent(
                    cafe_id=cafe_roast.id,
                    membership_id=membership.id,
                    staff_id=staff_roast.id,
                    idempotency_key=f"seed-cedar-{idx}-{s_i}",
                    source="scanner",
                    created_at=ev_time,
                )
            )

        if lifetime_redemptions > 0:
            db.add(
                Redemption(
                    cafe_id=cafe_roast.id,
                    membership_id=membership.id,
                    staff_id=staff_roast.id,
                    idempotency_key=f"seed-cedar-red-{idx}",
                    stamps_spent=cafe_roast.stamps_required,
                    reward_label=cafe_roast.reward,
                    customer_name_confirmed=True,
                    redeemed_at=now - timedelta(days=rng.randint(2, 11)),
                )
            )

    # Extra recent daily visits for a smooth 14-day chart
    first_member = db.scalar(select(Membership).where(Membership.card_token == "BR-CEDAR-OMAR02"))
    if first_member:
        for d in range(1, 14):
            extra_count = rng.randint(1, 3)
            for k in range(extra_count):
                db.add(
                    StampEvent(
                        cafe_id=cafe_roast.id,
                        membership_id=first_member.id,
                        staff_id=staff_roast.id,
                        idempotency_key=f"seed-trend-{d}-{k}",
                        source="scanner",
                        created_at=now - timedelta(days=d, hours=rng.randint(2, 14)),
                    )
                )

    # 4. Customers & Memberships for Kumo Matcha Bar (for cross-café isolation testing!)
    kumo_profiles = [
        ("Mehak Noor", "+923002220201", "BR-KUMO-MEHAK1", 4, True),
        ("Fawad Khan", "+923002220202", "BR-KUMO-FAWAD2", 6, True),
        ("Nadia Shah", "+923002220203", "BR-KUMO-NADIA3", 2, False),
    ]
    for idx, (name, phone, token, balance, consent) in enumerate(kumo_profiles):
        customer = Customer(name=name, phone=phone, created_at=now - timedelta(days=20 - idx))
        db.add(customer)
        db.flush()
        db.add(
            Membership(
                cafe_id=cafe_matcha.id,
                customer_id=customer.id,
                card_token=token,
                status=MembershipStatus.reward_earned if balance >= 6 else MembershipStatus.collecting,
                stamp_balance=balance,
                lifetime_stamps=balance,
                lifetime_redemptions=0,
                marketing_consent=consent,
                nearby_consent=consent,
                wallet_object_id=f"{cafe_matcha.wallet_class_id}.{token.replace('-', '_')}",
                wallet_sync_status=WalletSyncStatus.synced,
                wallet_last_synced_at=now - timedelta(days=idx + 1),
                last_visit_at=now - timedelta(days=idx + 1),
            )
        )

    # Initial message & audit entries
    if first_member:
        db.add(
            MessageLog(
                cafe_id=cafe_roast.id,
                membership_id=first_member.id,
                type=MessageType.welcome_card,
                channel="wallet_push",
                status=MessageStatus.sent,
                content="Welcome to Cedar & Steam! Collect 8 stamps for a free handcrafted coffee.",
                idempotency_key="seed-welcome-omar",
                sent_at=now - timedelta(days=12),
            )
        )

    db.add(
        AuditLog(
            cafe_id=cafe_roast.id,
            actor_staff_id=owner_roast.id,
            actor_label=owner_roast.email,
            action="cafe.rules_configured",
            entity_type="cafe",
            entity_id=cafe_roast.id,
            details_json=json.dumps({"stamps_required": 8, "cooldown_minutes": 5, "daily_stamp_limit": 4}),
            created_at=now - timedelta(days=14),
        )
    )
    db.commit()
    return True
