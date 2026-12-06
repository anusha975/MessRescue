import asyncio
import os
from datetime import date, datetime, timedelta, timezone
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.db.session import Base, get_db
from app.main import app
from app.models.auth_models import Hostel, HostelMember, Restaurant, User, UserRoleAssignment
from app.models.batch_models import BatchOrderRecord, PooledBatchRecord  # noqa: F401
from app.models.order_lifecycle_models import LifecycleOrderRecord, OrderNotificationRecord  # noqa: F401

TEST_JWT_SECRET = "test-supabase-jwt-secret-must-be-at-least-32-bytes"
TEST_DB_URL = "sqlite+aiosqlite:///./test_order_lifecycle.db"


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
def lifecycle_client():
    if os.path.exists("./test_order_lifecycle.db"):
        os.remove("./test_order_lifecycle.db")

    engine = create_async_engine(TEST_DB_URL, future=True)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def init_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            db.add_all([
                Hostel(id="h-nlg", name="Nilgiri Hostel", code="NLG-AB", student_capacity=480, is_demo=True),
                Restaurant(id="r-biryani", name="Deccan Handi & Biryani", cuisines=["Hyderabadi"], base_solo_delivery_fee=49.0, is_demo=True),
                Restaurant(id="r-wok", name="Wok & Roll Express", cuisines=["Asian"], base_solo_delivery_fee=45.0, is_demo=True),
                User(id="u-stu-1", email="s1@nlg.edu", full_name="Student One", active_role="student"),
                User(id="u-stu-2", email="s2@nlg.edu", full_name="Student Two", active_role="student"),
                User(id="u-rep", email="rep@nlg.edu", full_name="Nilgiri Rep", active_role="hostel_rep"),
                User(id="u-partner", email="partner@deccan.com", full_name="Deccan Partner", active_role="restaurant_partner"),
                UserRoleAssignment(user_id="u-stu-1", role="student", hostel_id="h-nlg", is_primary=True),
                UserRoleAssignment(user_id="u-stu-2", role="student", hostel_id="h-nlg", is_primary=True),
                UserRoleAssignment(user_id="u-rep", role="hostel_rep", hostel_id="h-nlg", is_primary=True),
                UserRoleAssignment(user_id="u-partner", role="restaurant_partner", restaurant_id="r-biryani", is_primary=True),
                HostelMember(hostel_id="h-nlg", user_id="u-stu-1", member_role="student"),
                HostelMember(hostel_id="h-nlg", user_id="u-stu-2", member_role="student"),
            ])
            now = datetime.now(timezone.utc)
            db.add(
                PooledBatchRecord(
                    id="b-1",
                    restaurant_id="r-biryani",
                    hostel_id="h-nlg",
                    meal_date=date(2026, 12, 3),
                    meal_slot="dinner",
                    delivery_slot="8:00 PM",
                    drop_point_label="Main Security Porch",
                    status="Filling",
                    min_orders_threshold=1,
                    target_orders=20,
                    max_capacity=35,
                    current_order_count=0,
                    base_solo_fee=49.0,
                    current_fee_per_order=35.0,
                    cutoff_at=now + timedelta(minutes=45),
                    is_demo=True,
                )
            )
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
    if os.path.exists("./test_order_lifecycle.db"):
        os.remove("./test_order_lifecycle.db")


def test_complete_order_lifecycle_and_state_validation(lifecycle_client):
    s1_h = {"Authorization": f"Bearer {make_jwt('u-stu-1', 's1@nlg.edu')}"}
    rep_h = {"Authorization": f"Bearer {make_jwt('u-rep', 'rep@nlg.edu')}"}
    partner_h = {"Authorization": f"Bearer {make_jwt('u-partner', 'partner@deccan.com')}"}

    # 1. Cross-restaurant cart validation rejected (400)
    bad_cart = lifecycle_client.post(
        "/api/orders/cart",
        headers=s1_h,
        json={
            "restaurant_id": "r-biryani",
            "batch_id": "b-1",
            "items": [
                {"dish_id": "w1", "dish_name": "Noodles", "restaurant_id": "r-wok", "quantity": 1, "unit_price": 165}
            ],
        },
    )
    assert bad_cart.status_code == 400

    # 2. Valid Cart creation with drop-point & delivery slot
    cart_res = lifecycle_client.post(
        "/api/orders/cart",
        headers=s1_h,
        json={
            "restaurant_id": "r-biryani",
            "batch_id": "b-1",
            "drop_point_label": "Night Canteen Courtyard",
            "delivery_slot": "8:00 PM",
            "items": [
                {"dish_id": "d1", "dish_name": "Chicken Dum Biryani", "restaurant_id": "r-biryani", "quantity": 2, "unit_price": 229}
            ],
        },
    )
    assert cart_res.status_code == 200
    order_id = cart_res.json()["id"]
    assert cart_res.json()["status"] == "Cart"
    assert cart_res.json()["subtotal"] == 458.0

    # 3. Declined sandbox payment keeps order in Cart (402)
    declined = lifecycle_client.post(
        "/api/orders/checkout",
        headers=s1_h,
        json={
            "order_id": order_id,
            "payment_method": "sandbox_upi_sim",
            "simulate_payment_outcome": "declined",
        },
    )
    assert declined.status_code == 402

    # 4. Successful sandbox checkout -> transitions Cart -> Waiting for batch + joins pool
    checkout = lifecycle_client.post(
        "/api/orders/checkout",
        headers=s1_h,
        json={
            "order_id": order_id,
            "payment_method": "sandbox_upi_sim",
            "simulate_payment_outcome": "success",
        },
    )
    assert checkout.status_code == 200
    body = checkout.json()
    assert body["status"] == "Waiting for batch"
    assert body["sandbox_txn_id"].startswith("SBX-TXN-")
    assert body["batch_current_orders"] == 1
    assert body["can_cancel"] is True

    # 5. Invalid state jump (Waiting for batch -> Delivered) blocked with 409
    bad_jump = lifecycle_client.patch(
        f"/api/orders/{order_id}/status",
        headers=partner_h,
        json={"next_status": "Delivered"},
    )
    assert bad_jump.status_code == 409

    # Student cannot advance status (403)
    stu_adv = lifecycle_client.patch(
        f"/api/orders/{order_id}/status",
        headers=s1_h,
        json={"next_status": "Batch confirmed"},
    )
    assert stu_adv.status_code == 403

    # 6. Full validated progression: Batch confirmed -> Restaurant accepted -> Preparing -> Ready for pickup -> Dispatched -> Delivered
    step_confirm = lifecycle_client.patch(
        f"/api/orders/{order_id}/status",
        headers=rep_h,
        json={"next_status": "Batch confirmed"},
    )
    assert step_confirm.status_code == 200
    assert step_confirm.json()["status"] == "Batch confirmed"
    assert step_confirm.json()["can_cancel"] is False

    # Student cannot cancel once Batch confirmed (409)
    late_cancel = lifecycle_client.post(f"/api/orders/{order_id}/cancel", headers=s1_h, json={})
    assert late_cancel.status_code == 409

    for next_st in ["Restaurant accepted", "Preparing", "Ready for pickup", "Dispatched", "Delivered"]:
        step = lifecycle_client.patch(
            f"/api/orders/{order_id}/status",
            headers=partner_h,
            json={"next_status": next_st},
        )
        assert step.status_code == 200
        assert step.json()["status"] == next_st

    # Terminal state rejects any further transition
    after_done = lifecycle_client.patch(
        f"/api/orders/{order_id}/status",
        headers=partner_h,
        json={"next_status": "Cancelled"},
    )
    assert after_done.status_code == 409

    # Notifications emitted for checkout + each transition
    notifs = lifecycle_client.get("/api/orders/notifications/me", headers=s1_h)
    assert notifs.status_code == 200
    assert len(notifs.json()) >= 6


def test_cancel_waiting_order_removes_from_pool_and_refunds_sandbox(lifecycle_client):
    s2_h = {"Authorization": f"Bearer {make_jwt('u-stu-2', 's2@nlg.edu')}"}

    lifecycle_client.post(
        "/api/orders/cart",
        headers=s2_h,
        json={
            "restaurant_id": "r-biryani",
            "batch_id": "b-1",
            "items": [
                {"dish_id": "d2", "dish_name": "Paneer Biryani", "restaurant_id": "r-biryani", "quantity": 1, "unit_price": 199}
            ],
        },
    )
    chk = lifecycle_client.post(
        "/api/orders/checkout",
        headers=s2_h,
        json={"payment_method": "sandbox_wallet_sim", "simulate_payment_outcome": "success"},
    )
    assert chk.status_code == 200
    oid = chk.json()["id"]
    assert chk.json()["batch_current_orders"] == 1

    # Cancel before cutoff -> Cancelled, sandbox refunded, pool count back to 0
    cancel_res = lifecycle_client.post(
        f"/api/orders/{oid}/cancel",
        headers=s2_h,
        json={"reason": "Heading home early"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "Cancelled"
    assert cancel_res.json()["payment_status"] == "refunded_sandbox"
    assert cancel_res.json()["batch_current_orders"] == 0
