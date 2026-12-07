import asyncio
import io
import os
from datetime import date, datetime, timedelta, timezone
import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings, get_settings
from app.core.deps import AuthenticatedContext
from app.core.rate_limit import rate_limiter
from app.db.session import Base, get_db
from app.main import app
from app.models.assistant_models import RestaurantMenuItemRecord
from app.models.auth_models import Hostel, HostelMember, Restaurant, User, UserRoleAssignment
from app.models.batch_models import BatchOrderRecord, PooledBatchRecord  # noqa: F401
from app.models.fee_models import FeePolicyRecord  # noqa: F401
from app.models.menu_models import MessMenuSlot, MessMenuUpload  # noqa: F401
from app.models.order_lifecycle_models import LifecycleOrderRecord, OrderNotificationRecord  # noqa: F401
from app.models.prediction_models import SkipPredictionRecord  # noqa: F401
from app.models.retention_models import PassSubscriptionRecord  # noqa: F401
from app.schemas.batch_schemas import JoinBatchRequest, OrderLineItem
from app.services import batch_service

TEST_JWT_SECRET = "test-supabase-jwt-secret-must-be-at-least-32-bytes"
TEST_DB_URL = "sqlite+aiosqlite:///./test_prod_ready.db"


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


def make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(250, 240, 220)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def prod_env():
    if os.path.exists("./test_prod_ready.db"):
        os.remove("./test_prod_ready.db")
    rate_limiter.clear()

    engine = create_async_engine(TEST_DB_URL, future=True)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def init_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            db.add_all(
                [
                    Hostel(id="h-a", name="KITSW Hostel A", code="KITSW-A", student_capacity=400, is_demo=True),
                    Hostel(id="h-b", name="KITSW Hostel B", code="KITSW-B", student_capacity=300, is_demo=True),
                    Restaurant(id="r-hbh", name="Hyderabad Biryani House", cuisines=["Biryani"], base_solo_delivery_fee=40.0, is_active=True, is_demo=True),
                    Restaurant(id="r-other", name="Other Kitchen", cuisines=["Chinese"], base_solo_delivery_fee=45.0, is_active=True, is_demo=True),
                    RestaurantMenuItemRecord(
                        id="item-veg-meal",
                        restaurant_id="r-hbh",
                        name="Veg Meals",
                        description="Balanced homestyle vegetarian thali",
                        price=90.0,
                        is_veg=True,
                        spice_level="mild",
                        dietary_tags=["budget", "comfort"],
                        is_available=True,
                        is_demo=True,
                    ),
                    RestaurantMenuItemRecord(
                        id="item-biryani",
                        restaurant_id="r-hbh",
                        name="Chicken Dum Biryani",
                        description="Classic spiced dum biryani",
                        price=160.0,
                        is_veg=False,
                        spice_level="medium",
                        dietary_tags=["popular"],
                        is_available=True,
                        is_demo=True,
                    ),
                    User(id="u-rep-a", email="repa@kitsw.edu", full_name="Rep A", active_role="hostel_rep"),
                    User(id="u-rep-b", email="repb@kitsw.edu", full_name="Rep B", active_role="hostel_rep"),
                    User(id="u-part-hbh", email="hbh@kitsw.edu", full_name="HBH Partner", active_role="restaurant_partner"),
                    User(id="u-part-other", email="otherk@kitsw.edu", full_name="Other Partner", active_role="restaurant_partner"),
                    User(id="u-admin", email="admin@kitsw.edu", full_name="Ops Admin", active_role="ops_admin"),
                    UserRoleAssignment(user_id="u-rep-a", role="hostel_rep", hostel_id="h-a", is_primary=True),
                    UserRoleAssignment(user_id="u-rep-b", role="hostel_rep", hostel_id="h-b", is_primary=True),
                    UserRoleAssignment(user_id="u-part-hbh", role="restaurant_partner", restaurant_id="r-hbh", is_primary=True),
                    UserRoleAssignment(user_id="u-part-other", role="restaurant_partner", restaurant_id="r-other", is_primary=True),
                    UserRoleAssignment(user_id="u-admin", role="ops_admin", is_primary=True),
                    HostelMember(hostel_id="h-a", user_id="u-rep-a", member_role="hostel_rep"),
                    HostelMember(hostel_id="h-b", user_id="u-rep-b", member_role="hostel_rep"),
                ]
            )
            for idx in range(1, 6):
                uid = f"u-s{idx}"
                db.add(User(id=uid, email=f"s{idx}@kitsw.edu", full_name=f"Student {idx}", active_role="student"))
                db.add(UserRoleAssignment(user_id=uid, role="student", hostel_id="h-a", is_primary=True))
                db.add(HostelMember(hostel_id="h-a", user_id=uid, member_role="student"))

            db.add(User(id="u-s-b", email="sb@kitsw.edu", full_name="Student B", active_role="student"))
            db.add(UserRoleAssignment(user_id="u-s-b", role="student", hostel_id="h-b", is_primary=True))
            db.add(HostelMember(hostel_id="h-b", user_id="u-s-b", member_role="student"))
            await db.commit()

    asyncio.run(init_db())

    async def override_db():
        async with SessionLocal() as session:
            yield session

    test_settings = Settings(
        DATABASE_URL=TEST_DB_URL,
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
        RATE_LIMIT_ENABLED=True,
        RATE_LIMIT_PER_MINUTE=180,
        RATE_LIMIT_SENSITIVE_PER_MINUTE=30,
    )
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    yield SessionLocal, test_settings

    app.dependency_overrides.clear()
    rate_limiter.clear()
    asyncio.run(engine.dispose())
    if os.path.exists("./test_prod_ready.db"):
        os.remove("./test_prod_ready.db")


def test_security_headers_health_upload_magic_bytes_and_rate_limit(prod_env):
    _, test_settings = prod_env
    rep_h = {"Authorization": f"Bearer {make_jwt('u-rep-a', 'repa@kitsw.edu')}"}

    with TestClient(app) as client:
        # 1. Root, Health & readiness endpoints
        root_res = client.get("/")
        assert root_res.status_code == 200
        assert root_res.json()["status"] == "ok"
        assert root_res.json()["docs"] == "/docs"

        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"
        assert h.headers["x-content-type-options"] == "nosniff"
        assert h.headers["x-frame-options"] == "DENY"
        assert "x-request-id" in h.headers

        r = client.get("/health/ready")
        assert r.status_code == 200
        assert r.json()["database"] == "connected"

        # 2. Magic-byte upload validation blocks spoofed HTML disguised as .png
        spoofed = client.post(
            "/api/v1/menus/extract",
            headers=rep_h,
            data={"week_start_date": "2026-12-07"},
            files={"file": ("evil.png", b"<script>alert(1)</script>", "application/octet-stream")},
        )
        assert spoofed.status_code == 400
        assert "Invalid PNG signature" in spoofed.json()["detail"]

        # Spoofed PDF rejected too
        spoofed_pdf = client.post(
            "/api/v1/menus/extract",
            headers=rep_h,
            data={"week_start_date": "2026-12-07"},
            files={"file": ("evil.pdf", b"not-actually-a-pdf", "application/pdf")},
        )
        assert spoofed_pdf.status_code == 400
        assert "Invalid PDF signature" in spoofed_pdf.json()["detail"]

        # 3. Rate limiting enforcement on sensitive bucket
        rate_limiter.clear()
        tight_settings = Settings(
            DATABASE_URL=TEST_DB_URL,
            SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
            RATE_LIMIT_ENABLED=True,
            RATE_LIMIT_PER_MINUTE=180,
            RATE_LIMIT_SENSITIVE_PER_MINUTE=2,
        )
        app.dependency_overrides[get_settings] = lambda: tight_settings

        # Two allowed hits (400 invalid upload still consumes quota)
        r1 = client.post("/api/v1/menus/extract", headers=rep_h, data={"week_start_date": "2026-12-07"}, files={"file": ("x.txt", b"a", "text/plain")})
        r2 = client.post("/api/v1/menus/extract", headers=rep_h, data={"week_start_date": "2026-12-07"}, files={"file": ("x.txt", b"a", "text/plain")})
        r3 = client.post("/api/v1/menus/extract", headers=rep_h, data={"week_start_date": "2026-12-07"}, files={"file": ("x.txt", b"a", "text/plain")})
        assert r1.status_code == 400
        assert r2.status_code == 400
        assert r3.status_code == 429
        assert "Retry-After" in r3.headers

        # Restore default settings for remainder of tests
        app.dependency_overrides[get_settings] = lambda: test_settings


def test_pooled_batch_concurrency_duplicate_and_capacity_safety(prod_env):
    SessionLocal, _ = prod_env

    async def run_concurrency():
        batch_id = "batch-conc-1"
        async with SessionLocal() as db:
            db.add(
                PooledBatchRecord(
                    id=batch_id,
                    restaurant_id="r-hbh",
                    hostel_id="h-a",
                    meal_date=date(2026, 12, 8),
                    meal_slot="dinner",
                    delivery_slot="8:00 PM",
                    drop_point_label="Main Gate",
                    status="Filling",
                    min_orders_threshold=2,
                    target_orders=10,
                    max_capacity=3,
                    current_order_count=0,
                    base_solo_fee=40.0,
                    current_fee_per_order=40.0,
                    cutoff_at=datetime.now(timezone.utc) + timedelta(minutes=45),
                )
            )
            await db.commit()

        async def join_as(uid: str):
            async with SessionLocal() as session:
                user = (await session.execute(select(User).where(User.id == uid))).scalar_one()
                ctx = AuthenticatedContext(
                    user=user,
                    role="student",
                    hostel_id="h-a",
                    restaurant_id=None,
                    room_number="101",
                    hostel_name="KITSW Hostel A",
                    restaurant_name=None,
                )
                payload = JoinBatchRequest(
                    items=[
                        OrderLineItem(
                            dish_id="item-veg-meal",
                            dish_name="Veg Meals",
                            restaurant_id="r-hbh",
                            quantity=1,
                            unit_price=90.0,
                        )
                    ]
                )
                return await batch_service.join_batch(session, batch_id, payload, ctx)

        # Case A: Same student fires 3 concurrent join requests -> exactly 1 succeeds, 2 raise 409 Conflict
        dup_outcomes = await asyncio.gather(
            join_as("u-s1"),
            join_as("u-s1"),
            join_as("u-s1"),
            return_exceptions=True,
        )
        ok_dup = [r for r in dup_outcomes if not isinstance(r, Exception)]
        err_dup = [r for r in dup_outcomes if isinstance(r, HTTPException)]
        assert len(ok_dup) == 1
        assert len(err_dup) == 2
        assert all(e.status_code == 409 for e in err_dup)

        # Case B: 4 more distinct students concurrently rush remaining 2 capacity slots (max_capacity=3)
        cap_outcomes = await asyncio.gather(
            join_as("u-s2"),
            join_as("u-s3"),
            join_as("u-s4"),
            join_as("u-s5"),
            return_exceptions=True,
        )
        ok_cap = [r for r in cap_outcomes if not isinstance(r, Exception)]
        err_cap = [r for r in cap_outcomes if isinstance(r, HTTPException)]
        assert len(ok_cap) == 2
        assert len(err_cap) == 2

        async with SessionLocal() as check_db:
            final_batch = (
                await check_db.execute(select(PooledBatchRecord).where(PooledBatchRecord.id == batch_id))
            ).scalar_one()
            active_rows = (
                await check_db.execute(
                    select(BatchOrderRecord).where(
                        BatchOrderRecord.batch_id == batch_id,
                        BatchOrderRecord.status == "active",
                    )
                )
            ).scalars().all()
            assert final_batch.current_order_count == 3
            assert len(active_rows) == 3

    asyncio.run(run_concurrency())


def test_e2e_student_ordering_rbac_cancel_guard_ws_and_pagination(prod_env):
    _ = prod_env
    rep_a_h = {"Authorization": f"Bearer {make_jwt('u-rep-a', 'repa@kitsw.edu')}"}
    rep_b_h = {"Authorization": f"Bearer {make_jwt('u-rep-b', 'repb@kitsw.edu')}"}
    s1_h = {"Authorization": f"Bearer {make_jwt('u-s1', 's1@kitsw.edu')}"}
    s2_h = {"Authorization": f"Bearer {make_jwt('u-s2', 's2@kitsw.edu')}"}
    sb_h = {"Authorization": f"Bearer {make_jwt('u-s-b', 'sb@kitsw.edu')}"}
    part_hbh_h = {"Authorization": f"Bearer {make_jwt('u-part-hbh', 'hbh@kitsw.edu')}"}
    part_other_h = {"Authorization": f"Bearer {make_jwt('u-part-other', 'otherk@kitsw.edu')}"}
    admin_h = {"Authorization": f"Bearer {make_jwt('u-admin', 'admin@kitsw.edu')}"}

    with TestClient(app) as client:
        # 1. Skip-Risk Prediction recommends backup batch
        pred_res = client.post(
            "/api/predictions/skip-risk",
            headers=rep_a_h,
            json={
                "hostel_id": "h-a",
                "meal_type": "dinner",
                "day_of_week": "Monday",
                "menu_items": ["Boiled Karela", "Plain Dal", "Rice"],
                "historical_skip_rate": 0.68,
                "previous_meal_rating": 2.3,
            },
        )
        assert pred_res.status_code == 200
        assert pred_res.json()["skip_probability"] >= 0.45

        # 2. Hostel Rep A opens pooled backup batch
        b_res = client.post(
            "/api/batches",
            headers=rep_a_h,
            json={
                "restaurant_id": "r-hbh",
                "hostel_id": "h-a",
                "meal_date": str(date(2026, 12, 9)),
                "meal_slot": "dinner",
                "delivery_slot": "8:00 PM",
                "drop_point_label": "KITSW A Porch",
                "min_orders_threshold": 2,
                "target_orders": 20,
                "max_capacity": 25,
                "base_solo_fee": 40.0,
                "cutoff_minutes_from_now": 45,
            },
        )
        assert b_res.status_code == 201
        batch_id = b_res.json()["id"]

        # 3. WebSocket rejects unauthenticated & wrong-hostel callers, allows Student 1
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(f"/api/batches/{batch_id}/ws"):
                pass

        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(f"/api/batches/{batch_id}/ws?token={make_jwt('u-s-b', 'sb@kitsw.edu')}"):
                pass

        with client.websocket_connect(f"/api/batches/{batch_id}/ws?token={make_jwt('u-s1', 's1@kitsw.edu')}") as ws:
            initial_msg = ws.receive_json()
            assert initial_msg["id"] == batch_id

        # 4. Student queries grounded AI Food Assistant
        assist_res = client.post(
            "/api/v1/assistant/recommend",
            headers=s1_h,
            json={"hostel_id": "h-a", "query": "I want vegetarian food under 110 without spice"},
        )
        assert assist_res.status_code == 200
        assert any(rec["dish_name"] == "Veg Meals" for rec in assist_res.json()["recommendations"])

        # 5. Student builds Cart & Checks Out into pooled batch
        cart_res = client.post(
            "/api/orders/cart",
            headers=s1_h,
            json={
                "restaurant_id": "r-hbh",
                "batch_id": batch_id,
                "delivery_slot": "8:00 PM",
                "drop_point_label": "KITSW A Porch",
                "items": [
                    {
                        "dish_id": "item-veg-meal",
                        "dish_name": "Veg Meals",
                        "restaurant_id": "r-hbh",
                        "quantity": 1,
                        "unit_price": 90.0,
                    }
                ],
            },
        )
        assert cart_res.status_code == 200
        assert cart_res.json()["status"] == "Cart"

        chk_res = client.post(
            "/api/orders/checkout",
            headers=s1_h,
            json={"batch_id": batch_id, "payment_method": "sandbox_upi_sim"},
        )
        assert chk_res.status_code == 200
        order_id = chk_res.json()["id"]
        assert chk_res.json()["status"] == "Waiting for batch"

        # 6. Student 2 also checks out -> batch grows to 2
        client.post(
            "/api/orders/cart",
            headers=s2_h,
            json={
                "restaurant_id": "r-hbh",
                "batch_id": batch_id,
                "delivery_slot": "8:00 PM",
                "drop_point_label": "KITSW A Porch",
                "items": [{"dish_id": "item-biryani", "dish_name": "Chicken Dum Biryani", "restaurant_id": "r-hbh", "quantity": 1, "unit_price": 160.0}],
            },
        )
        s2_chk = client.post("/api/orders/checkout", headers=s2_h, json={"batch_id": batch_id, "payment_method": "sandbox_upi_sim"})
        assert s2_chk.status_code == 200

        # 7. Cross-tenant unauthorized order cancel/modification checks (Rep B & Partner Other blocked with 403)
        rep_b_cancel = client.post(f"/api/orders/{order_id}/cancel", headers=rep_b_h, json={"reason": "hijack"})
        assert rep_b_cancel.status_code == 403

        partner_other_cancel = client.post(f"/api/orders/{order_id}/cancel", headers=part_other_h, json={"reason": "hijack"})
        assert partner_other_cancel.status_code == 403

        sb_view = client.get(f"/api/orders/{order_id}", headers=sb_h)
        assert sb_view.status_code == 403

        # 8. Pagination works on /api/batches and /api/orders
        page_orders = client.get("/api/orders?limit=1&offset=0", headers=admin_h)
        assert page_orders.status_code == 200
        assert len(page_orders.json()) == 1

        page_batches = client.get("/api/batches?limit=1&offset=0", headers=admin_h)
        assert page_batches.status_code == 200
        assert len(page_batches.json()) == 1

        # 9. Restaurant partner advances order to Delivered & Ops Dashboard reflects live activity
        for next_st in ["Batch confirmed", "Restaurant accepted", "Preparing", "Ready for pickup", "Dispatched", "Delivered"]:
            step_res = client.patch(
                f"/api/orders/{order_id}/status",
                headers=part_hbh_h,
                json={"next_status": next_st},
            )
            assert step_res.status_code == 200
            assert step_res.json()["status"] == next_st

        ops_res = client.get("/api/v1/analytics/ops-dashboard", headers=admin_h)
        assert ops_res.status_code == 200
        assert ops_res.json()["overview"]["total_active_hostels"] >= 2
