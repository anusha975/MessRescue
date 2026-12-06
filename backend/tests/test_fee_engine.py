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
from app.models.fee_models import FeePolicyRecord  # noqa: F401
from app.schemas.fee_schemas import FeeCalculationRequest
from app.services.fee_engine import DEFAULT_FALLBACK_POLICY, calculate_dynamic_delivery_fee

TEST_JWT_SECRET = "test-supabase-jwt-secret-must-be-at-least-32-bytes"
TEST_DB_URL = "sqlite+aiosqlite:///./test_fee_engine.db"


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


def test_illustrative_20_orders_scenario():
    res = calculate_dynamic_delivery_fee(
        FeeCalculationRequest(
            solo_delivery_cost=40.0,
            total_delivery_cost=100.0,
            confirmed_orders=20,
            swiggy_promo_subsidy_per_order=0.0,
            subscription_status="free",
        ),
        DEFAULT_FALLBACK_POLICY,
    )
    assert res.total_delivery_cost == 100.0
    assert res.delivery_cost_per_order == 5.0
    assert res.student_delivery_fee == 5.0
    assert res.savings_per_student == 35.0
    assert res.platform_contribution == 0.0
    assert res.comparison.solo_delivery == 40.0
    assert res.comparison.pooled_delivery == 5.0
    assert res.comparison.potential_saving == 35.0


def test_live_comparison_35_vs_10_scenario():
    res = calculate_dynamic_delivery_fee(
        FeeCalculationRequest(
            solo_delivery_cost=35.0,
            total_delivery_cost=100.0,
            confirmed_orders=10,
            subscription_status="free",
        ),
        DEFAULT_FALLBACK_POLICY,
    )
    assert res.comparison.solo_delivery == 35.0
    assert res.comparison.pooled_delivery == 10.0
    assert res.comparison.potential_saving == 25.0
    assert "demo" in res.comparison.disclaimer.lower()


def test_fee_recalculation_as_orders_join():
    fees = [
        calculate_dynamic_delivery_fee(
            FeeCalculationRequest(
                solo_delivery_cost=40.0,
                total_delivery_cost=100.0,
                confirmed_orders=n,
            ),
            DEFAULT_FALLBACK_POLICY,
        ).student_delivery_fee
        for n in (1, 4, 5, 10, 20)
    ]
    assert fees == [40.0, 25.0, 20.0, 10.0, 5.0]


def test_pass_holder_discounts_and_promo_subsidy():
    # Free user with ₹3 Swiggy promo subsidy on 10-order ₹100 batch (₹10 raw -> ₹7 student fee)
    free_promo = calculate_dynamic_delivery_fee(
        FeeCalculationRequest(
            solo_delivery_cost=35.0,
            total_delivery_cost=100.0,
            confirmed_orders=10,
            swiggy_promo_subsidy_per_order=3.0,
            subscription_status="free",
        ),
        DEFAULT_FALLBACK_POLICY,
    )
    assert free_promo.student_delivery_fee == 7.0
    assert free_promo.swiggy_subsidy == 3.0
    assert free_promo.platform_contribution == 3.0

    # Pro Pass user with 10+ orders gets ₹0 delivery fee
    pro_user = calculate_dynamic_delivery_fee(
        FeeCalculationRequest(
            solo_delivery_cost=35.0,
            total_delivery_cost=100.0,
            confirmed_orders=10,
            swiggy_promo_subsidy_per_order=0.0,
            subscription_status="pro_pass",
        ),
        DEFAULT_FALLBACK_POLICY,
    )
    assert pro_user.delivery_cost_per_order == 10.0
    assert pro_user.pass_discount == 10.0
    assert pro_user.student_delivery_fee == 0.0
    assert pro_user.savings_per_student == 35.0
    assert pro_user.platform_contribution == 10.0

    # Pro Pass below 10 orders (e.g., 5 orders -> ₹20 raw) is capped at ₹9
    pro_small = calculate_dynamic_delivery_fee(
        FeeCalculationRequest(
            solo_delivery_cost=35.0,
            total_delivery_cost=100.0,
            confirmed_orders=5,
            subscription_status="pro_pass",
        ),
        DEFAULT_FALLBACK_POLICY,
    )
    assert pro_small.student_delivery_fee == 9.0
    assert pro_small.pass_discount == 11.0


def test_minimum_guarantee_shortfall_absorption():
    # 2 orders in a batch with min_guaranteed_batch_size=5 and ₹100 rider cost
    res = calculate_dynamic_delivery_fee(
        FeeCalculationRequest(
            solo_delivery_cost=40.0,
            total_delivery_cost=100.0,
            confirmed_orders=2,
            min_guaranteed_batch_size=5,
            minimum_guarantee_mode="platform_absorbs_shortfall",
        ),
        DEFAULT_FALLBACK_POLICY,
    )
    assert res.minimum_guarantee_applied is True
    assert res.effective_orders_divisor == 5
    assert res.delivery_cost_per_order == 20.0
    assert res.student_delivery_fee == 20.0
    # Actual rider cost per order = 50; student pays 20 -> platform absorbs 30/order (60 total)
    assert res.swiggy_subsidy == 30.0
    assert res.batch_total_platform_contribution == 60.0


def test_batch_failure_fallback_scenario():
    res = calculate_dynamic_delivery_fee(
        FeeCalculationRequest(
            solo_delivery_cost=35.0,
            total_delivery_cost=100.0,
            confirmed_orders=2,
            batch_failed_fallback=True,
        ),
        DEFAULT_FALLBACK_POLICY,
    )
    assert res.batch_failed_fallback is True
    assert res.student_delivery_fee == 35.0
    assert res.savings_per_student == 0.0
    assert res.platform_contribution == 0.0


@pytest.fixture()
def fee_client():
    if os.path.exists("./test_fee_engine.db"):
        os.remove("./test_fee_engine.db")

    engine = create_async_engine(TEST_DB_URL, future=True)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def init_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            db.add_all([
                Hostel(id="h-1", name="Nilgiri Hostel", code="NLG-AB", student_capacity=480, is_demo=True),
                Restaurant(id="r-1", name="Hyderabad Biryani House", cuisines=["Hyderabadi"], is_demo=True),
                User(id="u-stu", email="stu@campus.edu", full_name="Student", active_role="student"),
                User(id="u-adm", email="adm@swiggy.com", full_name="Admin", active_role="ops_admin"),
                UserRoleAssignment(user_id="u-stu", role="student", hostel_id="h-1", is_primary=True),
                UserRoleAssignment(user_id="u-adm", role="ops_admin", is_primary=True),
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
    if os.path.exists("./test_fee_engine.db"):
        os.remove("./test_fee_engine.db")


def test_configurable_fee_policy_api_and_rbac(fee_client):
    stu_h = {"Authorization": f"Bearer {make_jwt('u-stu', 'stu@campus.edu')}"}
    adm_h = {"Authorization": f"Bearer {make_jwt('u-adm', 'adm@swiggy.com')}"}

    # Student cannot create fee policies
    assert fee_client.post(
        "/api/fees/policies",
        headers=stu_h,
        json={"name": "Unauthorized Override", "solo_delivery_cost": 50.0},
    ).status_code == 403

    # Ops Admin creates a restaurant/hostel/slot-specific configurable policy
    pol_res = fee_client.post(
        "/api/fees/policies",
        headers=adm_h,
        json={
            "name": "Hyderabad Biryani · Nilgiri 8 PM Promo",
            "restaurant_id": "r-1",
            "hostel_id": "h-1",
            "delivery_slot": "8:00 PM",
            "solo_delivery_cost": 40.0,
            "total_batch_rider_cost": 120.0,
            "min_guaranteed_batch_size": 6,
            "swiggy_promo_subsidy_per_order": 2.0,
            "is_demo_assumption": True,
        },
    )
    assert pol_res.status_code == 201

    # Calculate endpoint automatically resolves the scoped policy
    calc_res = fee_client.post(
        "/api/fees/calculate",
        headers=stu_h,
        json={
            "confirmed_orders": 12,
            "restaurant_id": "r-1",
            "hostel_id": "h-1",
            "delivery_slot": "8:00 PM",
            "subscription_status": "free",
        },
    )
    assert calc_res.status_code == 200
    body = calc_res.json()
    assert body["policy_name"] == "Hyderabad Biryani · Nilgiri 8 PM Promo"
    assert body["total_delivery_cost"] == 120.0
    assert body["delivery_cost_per_order"] == 10.0  # 120 / 12
    assert body["swiggy_subsidy"] == 2.0
    assert body["student_delivery_fee"] == 8.0
    assert body["savings_per_student"] == 32.0
