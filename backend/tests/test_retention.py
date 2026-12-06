import asyncio
import os
from datetime import datetime, timedelta, timezone
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.db.session import Base, get_db
from app.main import app
from app.models.auth_models import Hostel, Restaurant, User, UserRoleAssignment
from app.models.retention_models import (  # noqa: F401
    PassSubscriptionRecord,
    RetentionConfigRecord,
    RewardTransactionRecord,
    StudentRetentionProfileRecord,
    WeekendDineoutGroupRecord,
)

TEST_JWT_SECRET = "test-supabase-jwt-secret-must-be-at-least-32-bytes"
TEST_DB_URL = "sqlite+aiosqlite:///./test_retention.db"


def make_jwt(user_id: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": user_id,
            "email": email,
            "aud": "authenticated",
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


@pytest.fixture()
def retention_client():
    if os.path.exists("./test_retention.db"):
        os.remove("./test_retention.db")

    engine = create_async_engine(TEST_DB_URL, future=True)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def init_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            db.add_all([
                Hostel(id="h-nlg", name="Nilgiri Hostel", code="NLG-AB", student_capacity=480, is_demo=True),
                Restaurant(id="r-biryani", name="Deccan Handi & Biryani", cuisines=["Hyderabadi"], is_demo=True),
                User(id="u-s1", email="s1@nlg.edu", full_name="Aarav Student", active_role="student"),
                User(id="u-s2", email="s2@nlg.edu", full_name="Meera Student", active_role="student"),
                User(id="u-admin", email="admin@swiggy.com", full_name="Ops Admin", active_role="ops_admin"),
                UserRoleAssignment(user_id="u-s1", role="student", hostel_id="h-nlg", is_primary=True),
                UserRoleAssignment(user_id="u-s2", role="student", hostel_id="h-nlg", is_primary=True),
                UserRoleAssignment(user_id="u-admin", role="ops_admin", is_primary=True),
            ])
            await db.commit()

    asyncio.run(init_db())

    async def override_db():
        async with SessionLocal() as session:
            yield session

    test_settings = Settings(DATABASE_URL=TEST_DB_URL, SUPABASE_JWT_SECRET=TEST_JWT_SECRET)
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    asyncio.run(engine.dispose())
    if os.path.exists("./test_retention.db"):
        os.remove("./test_retention.db")


def test_pass_subscription_renewal_cancellation_and_admin_config(retention_client):
    s1_h = {"Authorization": f"Bearer {make_jwt('u-s1', 's1@nlg.edu')}"}
    admin_h = {"Authorization": f"Bearer {make_jwt('u-admin', 'admin@swiggy.com')}"}

    # 1. Student cannot update rewards config (403)
    assert retention_client.put(
        "/api/retention/config",
        headers=s1_h,
        json={"weekly_pass_price": 1.0},
    ).status_code == 403

    # 2. Admin updates configurable weekly/monthly prices & streak reward
    cfg_res = retention_client.put(
        "/api/retention/config",
        headers=admin_h,
        json={
            "weekly_pass_price": 29.0,
            "monthly_pass_price": 99.0,
            "pass_fee_cap": 9.0,
            "pass_free_fee_min_orders": 10,
            "student_bundle_discount_pct": 20.0,
            "referral_bonus_referrer": 35.0,
            "referral_bonus_referee": 25.0,
            "streak_target_orders": 3,
            "streak_bonus_dinecash": 50.0,
            "dineout_group_discount_pct": 10.0,
        },
    )
    assert cfg_res.status_code == 200
    assert cfg_res.json()["weekly_pass_price"] == 29.0
    assert cfg_res.json()["streak_target_orders"] == 3

    # 3. Student subscribes to Weekly Pass (₹29)
    sub_w = retention_client.post(
        "/api/retention/pass/subscribe",
        headers=s1_h,
        json={"plan_type": "weekly", "payment_method": "sandbox_upi_sim"},
    )
    assert sub_w.status_code == 200
    assert sub_w.json()["status"] == "active"
    assert sub_w.json()["price_paid"] == 29.0
    assert sub_w.json()["discount_eligible"] is True
    assert sub_w.json()["bundle_discount_pct"] == 20.0
    assert sub_w.json()["days_remaining"] >= 6

    # 4. Renew extends expiry
    renew = retention_client.post("/api/retention/pass/renew", headers=s1_h)
    assert renew.status_code == 200
    assert renew.json()["days_remaining"] >= 13

    # 5. Cancel disables discount eligibility
    cancel = retention_client.post("/api/retention/pass/cancel", headers=s1_h)
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "cancelled"
    assert cancel.json()["discount_eligible"] is False


def test_referrals_dinecash_streaks_and_weekend_dineout(retention_client):
    s1_h = {"Authorization": f"Bearer {make_jwt('u-s1', 's1@nlg.edu')}"}
    s2_h = {"Authorization": f"Bearer {make_jwt('u-s2', 's2@nlg.edu')}"}

    # 1. Fetch s1 referral code
    s1_dash = retention_client.get("/api/retention/me", headers=s1_h).json()
    s1_code = s1_dash["referral_code"]

    # Self-referral blocked (400)
    assert retention_client.post(
        "/api/retention/referrals/apply",
        headers=s1_h,
        json={"referral_code": s1_code},
    ).status_code == 400

    # 2. s2 applies s1's referral code -> both earn DineCash
    s2_ref = retention_client.post(
        "/api/retention/referrals/apply",
        headers=s2_h,
        json={"referral_code": s1_code},
    )
    assert s2_ref.status_code == 200
    assert s2_ref.json()["dinecash_balance"] == 25.0

    # Duplicate referral blocked (409)
    assert retention_client.post(
        "/api/retention/referrals/apply",
        headers=s2_h,
        json={"referral_code": s1_code},
    ).status_code == 409

    # s1 received referrer bonus (30.0 default)
    s1_after_ref = retention_client.get("/api/retention/me", headers=s1_h).json()
    assert s1_after_ref["dinecash_balance"] == 30.0

    # 3. Record 5 streak orders -> triggers ₹40 streak bonus!
    for idx in range(5):
        st_res = retention_client.post(
            "/api/retention/streaks/record",
            headers=s1_h,
            json={"order_code": f"MR-{100 + idx}"},
        )
        assert st_res.status_code == 200

    s1_after_streak = retention_client.get("/api/retention/me", headers=s1_h).json()
    assert s1_after_streak["current_streak"] == 5
    assert s1_after_streak["dinecash_balance"] == 70.0  # 30 referral + 40 streak
    assert len(s1_after_streak["reward_history"]) == 2

    # 4. Weekend Dineout: <4 friends rejected (422)
    too_small = retention_client.post(
        "/api/retention/dineout/groups",
        headers=s1_h,
        json={
            "restaurant_id": "r-biryani",
            "title": "Mini Outing",
            "friends": [
                {"name": "Aarav", "share_weight": 1},
                {"name": "Rohan", "share_weight": 1},
            ],
            "estimated_bill": 1000,
        },
    )
    assert too_small.status_code == 422

    # 5. Valid 5-friend Weekend Dineout applying ₹50 DineCash
    dineout = retention_client.post(
        "/api/retention/dineout/groups",
        headers=s1_h,
        json={
            "restaurant_id": "r-biryani",
            "title": "Post-Exam Biryani Feast",
            "outing_time_label": "Saturday · 8:00 PM",
            "friends": [
                {"name": "Aarav", "share_weight": 1},
                {"name": "Rohan", "share_weight": 1},
                {"name": "Kabir", "share_weight": 1},
                {"name": "Neha", "share_weight": 1},
                {"name": "Meera", "share_weight": 1},
            ],
            "estimated_bill": 2000.0,
            "use_dinecash": 50.0,
        },
    )
    assert dineout.status_code == 200
    d_body = dineout.json()
    assert d_body["group_size"] == 5
    assert d_body["group_discount_amount"] == 240.0  # 12% of 2000
    assert d_body["dinecash_applied"] == 50.0
    assert d_body["net_payable_bill"] == 1710.0  # 2000 - 240 - 50
    assert d_body["per_person_cost"] == 342.0
    assert d_body["invite_code"].startswith("DINE-")
    assert round(sum(f["amount_due"] for f in d_body["split_breakdown"]), 2) == 1710.0
