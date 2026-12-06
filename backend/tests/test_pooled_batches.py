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

TEST_JWT_SECRET = "test-supabase-jwt-secret-must-be-at-least-32-bytes"
TEST_DB_URL = "sqlite+aiosqlite:///./test_batches.db"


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
def batch_client():
    if os.path.exists("./test_batches.db"):
        os.remove("./test_batches.db")

    engine = create_async_engine(TEST_DB_URL, future=True)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def init_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            db.add_all([
                Hostel(id="hostel-kitsw-a", name="KITSW Hostel A", code="KITSW-A", student_capacity=400, is_demo=True),
                Hostel(id="hostel-kitsw-b", name="KITSW Hostel B", code="KITSW-B", student_capacity=300, is_demo=True),
                Restaurant(id="rest-hbh", name="Hyderabad Biryani House", cuisines=["Hyderabadi"], base_solo_delivery_fee=49.0, is_demo=True),
                Restaurant(id="rest-wok", name="Wok Express", cuisines=["Asian"], base_solo_delivery_fee=45.0, is_demo=True),
                User(id="u-rep", email="rep@kitsw.edu", full_name="KITSW Rep", active_role="hostel_rep"),
                User(id="u-s1", email="s1@kitsw.edu", full_name="Student One", active_role="student"),
                User(id="u-s2", email="s2@kitsw.edu", full_name="Student Two", active_role="student"),
                User(id="u-s3", email="s3@kitsw.edu", full_name="Student Three", active_role="student"),
                User(id="u-other", email="other@kitsw.edu", full_name="Hostel B Student", active_role="student"),
                UserRoleAssignment(user_id="u-rep", role="hostel_rep", hostel_id="hostel-kitsw-a", is_primary=True),
                UserRoleAssignment(user_id="u-s1", role="student", hostel_id="hostel-kitsw-a", is_primary=True),
                UserRoleAssignment(user_id="u-s2", role="student", hostel_id="hostel-kitsw-a", is_primary=True),
                UserRoleAssignment(user_id="u-s3", role="student", hostel_id="hostel-kitsw-a", is_primary=True),
                UserRoleAssignment(user_id="u-other", role="student", hostel_id="hostel-kitsw-b", is_primary=True),
                HostelMember(hostel_id="hostel-kitsw-a", user_id="u-rep", member_role="hostel_rep"),
                HostelMember(hostel_id="hostel-kitsw-a", user_id="u-s1", member_role="student"),
                HostelMember(hostel_id="hostel-kitsw-a", user_id="u-s2", member_role="student"),
                HostelMember(hostel_id="hostel-kitsw-a", user_id="u-s3", member_role="student"),
                HostelMember(hostel_id="hostel-kitsw-b", user_id="u-other", member_role="student"),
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
    if os.path.exists("./test_batches.db"):
        os.remove("./test_batches.db")


def test_pooled_batch_lifecycle_rules_cancel_and_confirm(batch_client):
    rep_h = {"Authorization": f"Bearer {make_jwt('u-rep', 'rep@kitsw.edu')}"}
    s1_h = {"Authorization": f"Bearer {make_jwt('u-s1', 's1@kitsw.edu')}"}
    s2_h = {"Authorization": f"Bearer {make_jwt('u-s2', 's2@kitsw.edu')}"}
    s3_h = {"Authorization": f"Bearer {make_jwt('u-s3', 's3@kitsw.edu')}"}
    other_h = {"Authorization": f"Bearer {make_jwt('u-other', 'other@kitsw.edu')}"}

    # 1. Create batch (Hyderabad Biryani House, KITSW Hostel A, 8:00 PM)
    create_res = batch_client.post(
        "/api/batches",
        headers=rep_h,
        json={
            "restaurant_id": "rest-hbh",
            "hostel_id": "hostel-kitsw-a",
            "meal_date": str(date(2026, 12, 3)),
            "meal_slot": "dinner",
            "delivery_slot": "8:00 PM",
            "drop_point_label": "Main Security Porch",
            "min_orders_threshold": 2,
            "target_orders": 20,
            "max_capacity": 3,
            "base_solo_fee": 49.0,
            "cutoff_minutes_from_now": 45,
        },
    )
    assert create_res.status_code == 201
    batch = create_res.json()
    batch_id = batch["id"]
    assert batch["status"] == "Filling"
    assert batch["restaurant_name"] == "Hyderabad Biryani House"
    assert batch["hostel_name"] == "KITSW Hostel A"
    assert batch["slot"] == "8:00 PM"

    # Duplicate active batch for same (restaurant, hostel, slot, drop_point) rejected
    dup_batch = batch_client.post(
        "/api/batches",
        headers=rep_h,
        json={
            "restaurant_id": "rest-hbh",
            "hostel_id": "hostel-kitsw-a",
            "meal_date": str(date(2026, 12, 3)),
            "delivery_slot": "8:00 PM",
            "drop_point_label": "Main Security Porch",
        },
    )
    assert dup_batch.status_code == 409

    # 2. Cross-restaurant dish mixing MUST be rejected (Rule 7)
    mixed_res = batch_client.post(
        f"/api/batches/{batch_id}/join",
        headers=s1_h,
        json={
            "items": [
                {
                    "dish_id": "d-wok-1",
                    "dish_name": "Hakka Noodles",
                    "restaurant_id": "rest-wok",
                    "quantity": 1,
                    "unit_price": 165.0,
                }
            ]
        },
    )
    assert mixed_res.status_code == 400
    assert "cannot be combined" in mixed_res.json()["detail"].lower()

    # Wrong hostel student MUST be rejected (Rule 2)
    wrong_hostel = batch_client.post(
        f"/api/batches/{batch_id}/join",
        headers=other_h,
        json={
            "items": [
                {
                    "dish_id": "d-hbh-1",
                    "dish_name": "Chicken Dum Biryani",
                    "restaurant_id": "rest-hbh",
                    "quantity": 1,
                    "unit_price": 229.0,
                }
            ]
        },
    )
    assert wrong_hostel.status_code == 403

    # 3. Student 1 joins batch
    j1 = batch_client.post(
        f"/api/batches/{batch_id}/join",
        headers=s1_h,
        json={
            "items": [
                {
                    "dish_id": "d-hbh-1",
                    "dish_name": "Chicken Dum Biryani",
                    "restaurant_id": "rest-hbh",
                    "quantity": 1,
                    "unit_price": 229.0,
                }
            ]
        },
    )
    assert j1.status_code == 200
    assert j1.json()["current_orders"] == 1
    assert j1.json()["my_order"]["subtotal"] == 229.0

    # Duplicate join by Student 1 blocked (409)
    dup_join = batch_client.post(
        f"/api/batches/{batch_id}/join",
        headers=s1_h,
        json={
            "items": [
                {
                    "dish_id": "d-hbh-1",
                    "dish_name": "Chicken Dum Biryani",
                    "restaurant_id": "rest-hbh",
                    "quantity": 1,
                    "unit_price": 229.0,
                }
            ]
        },
    )
    assert dup_join.status_code == 409

    # Student 1 updates order items before cutoff
    upd = batch_client.put(
        f"/api/batches/{batch_id}/order",
        headers=s1_h,
        json={
            "items": [
                {
                    "dish_id": "d-hbh-1",
                    "dish_name": "Chicken Dum Biryani",
                    "restaurant_id": "rest-hbh",
                    "quantity": 2,
                    "unit_price": 229.0,
                }
            ]
        },
    )
    assert upd.status_code == 200
    assert upd.json()["current_orders"] == 1  # count unchanged
    assert upd.json()["my_order"]["subtotal"] == 458.0

    # Student 2 and Student 3 join -> batch hits max_capacity=3
    assert batch_client.post(
        f"/api/batches/{batch_id}/join",
        headers=s2_h,
        json={"items": [{"dish_id": "d-2", "dish_name": "Paneer Biryani", "restaurant_id": "rest-hbh", "quantity": 1, "unit_price": 199.0}]},
    ).status_code == 200
    j3 = batch_client.post(
        f"/api/batches/{batch_id}/join",
        headers=s3_h,
        json={"items": [{"dish_id": "d-3", "dish_name": "Egg Bowl", "restaurant_id": "rest-hbh", "quantity": 1, "unit_price": 159.0}]},
    )
    assert j3.status_code == 200
    assert j3.json()["current_orders"] == 3

    # 4. Student 2 cancels before cutoff -> removed from pool count
    c2 = batch_client.post(f"/api/batches/{batch_id}/cancel", headers=s2_h, json={"reason": "Changed mind"})
    assert c2.status_code == 200
    assert c2.json()["current_orders"] == 2
    assert len(c2.json()["active_participants"]) == 2

    # 5. Authenticated WebSocket receives live batch state
    with batch_client.websocket_connect(f"/api/batches/{batch_id}/ws?token={make_jwt('u-s1', 's1@kitsw.edu')}") as ws:
        initial_msg = ws.receive_json()
        assert initial_msg["id"] == batch_id
        assert initial_msg["current_orders"] == 2

    # 6. Close batch -> threshold (2) met -> Confirmed with single-restaurant rider trip
    closed = batch_client.post(f"/api/batches/{batch_id}/close", headers=rep_h)
    assert closed.status_code == 200
    assert closed.json()["status"] == "Confirmed"
    assert closed.json()["rider_trip_id"].startswith("TRIP-")
    assert all(p["fulfillment_mode"] == "pooled_batch" for p in closed.json()["active_participants"])

    # Cannot cancel after Confirmed
    late_cancel = batch_client.post(f"/api/batches/{batch_id}/cancel", headers=s1_h, json={})
    assert late_cancel.status_code == 409


def test_batch_failure_triggers_regular_delivery_fallback(batch_client):
    rep_h = {"Authorization": f"Bearer {make_jwt('u-rep', 'rep@kitsw.edu')}"}
    s1_h = {"Authorization": f"Bearer {make_jwt('u-s1', 's1@kitsw.edu')}"}

    # Create batch requiring min 5 orders
    create_res = batch_client.post(
        "/api/batches",
        headers=rep_h,
        json={
            "restaurant_id": "rest-wok",
            "hostel_id": "hostel-kitsw-a",
            "meal_date": str(date(2026, 12, 4)),
            "delivery_slot": "8:30 PM",
            "drop_point_label": "Main Security Porch",
            "min_orders_threshold": 5,
            "target_orders": 20,
            "max_capacity": 30,
            "base_solo_fee": 45.0,
        },
    )
    assert create_res.status_code == 201
    batch_id = create_res.json()["id"]

    # Only 1 student joins
    j1 = batch_client.post(
        f"/api/batches/{batch_id}/join",
        headers=s1_h,
        json={"items": [{"dish_id": "w-1", "dish_name": "Hakka Noodles", "restaurant_id": "rest-wok", "quantity": 1, "unit_price": 165.0}]},
    )
    assert j1.status_code == 200

    # Close batch -> fails threshold -> converts active order to regular_delivery_fallback
    closed = batch_client.post(f"/api/batches/{batch_id}/close", headers=rep_h)
    assert closed.status_code == 200
    body = closed.json()
    assert body["status"] == "Failed"
    assert "fallback" in body["failure_reason"].lower()
    assert body["active_participants"][0]["fulfillment_mode"] == "regular_delivery_fallback"
    assert body["active_participants"][0]["delivery_fee"] == 45.0
