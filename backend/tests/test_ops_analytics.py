import asyncio
import os
from datetime import datetime, timedelta, timezone
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.db.demo_analytics_seed import seed_demo_analytics_records
from app.db.session import Base, get_db
from app.main import app
from app.models.auth_models import Hostel, HostelMember, Order, Restaurant, User, UserRoleAssignment
from app.models.batch_models import BatchOrderRecord, PooledBatchRecord  # noqa: F401
from app.models.prediction_models import SkipPredictionRecord  # noqa: F401
from app.models.retention_models import PassSubscriptionRecord, RewardTransactionRecord  # noqa: F401

TEST_JWT_SECRET = "test-supabase-jwt-secret-must-be-at-least-32-bytes"
TEST_DB_URL = "sqlite+aiosqlite:///./test_ops_analytics.db"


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
def ops_client():
    if os.path.exists("./test_ops_analytics.db"):
        os.remove("./test_ops_analytics.db")

    engine = create_async_engine(TEST_DB_URL, future=True)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def init_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            db.add_all([
                User(id="u-admin", email="admin@swiggy.com", full_name="Ops Admin", active_role="ops_admin"),
                User(id="u-stu", email="stu@campus.edu", full_name="Student", active_role="student"),
                UserRoleAssignment(user_id="u-admin", role="ops_admin", is_primary=True),
                UserRoleAssignment(user_id="u-stu", role="student", is_primary=True),
            ])
            await db.commit()
            await seed_demo_analytics_records(db)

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
    if os.path.exists("./test_ops_analytics.db"):
        os.remove("./test_ops_analytics.db")


def test_ops_dashboard_all_six_sections_filters_and_csv(ops_client):
    stu_h = {"Authorization": f"Bearer {make_jwt('u-stu', 'stu@campus.edu')}"}
    admin_h = {"Authorization": f"Bearer {make_jwt('u-admin', 'admin@swiggy.com')}"}

    # 1. Student cannot access Swiggy Ops analytics (403)
    assert ops_client.get("/api/analytics/ops-dashboard", headers=stu_h).status_code == 403

    # 2. Ops Admin gets all 6 sections aggregated from DB records
    res = ops_client.get("/api/analytics/ops-dashboard", headers=admin_h)
    assert res.status_code == 200
    data = res.json()

    assert data["contains_demo_data"] is True
    assert "forecasts" in data["demand_forecasting"]["is_forecast_label"].lower()

    # Overview
    ov = data["overview"]
    assert ov["total_active_hostels"] == 3
    assert ov["registered_students"] == 20
    assert ov["total_pooled_orders"] > 0
    assert ov["active_batches"] == 1
    assert ov["avg_batch_fill_rate_pct"] > 0

    # Batch Analytics
    ba = data["batch_analytics"]
    assert ba["open_batches"] == 1
    assert ba["completed_batches"] == 3
    assert ba["failed_batches"] == 1
    assert ba["avg_pool_fill_time_mins"] > 0

    # Restaurant Analytics
    assert len(data["restaurant_analytics"]["partners"]) == 3

    # Financial Analytics
    fin = data["financial_analytics"]
    assert fin["solo_delivery_cost_total"] > fin["pooled_delivery_cost_total"]
    assert fin["student_savings_total"] > 0
    assert fin["pass_conversion_pct"] == 30.0
    assert fin["repeat_order_rate_pct"] > 0

    # Pilot Performance (Test vs Control)
    pp = data["pilot_performance"]
    assert pp["test_cohort"]["hostels_count"] == 2
    assert pp["control_cohort"]["hostels_count"] == 1
    assert pp["test_cohort"]["cost_per_delivery"] < pp["control_cohort"]["cost_per_delivery"]
    assert len(pp["four_week_retention"]) == 4

    # 3. Hostel & Restaurant filters scope metrics properly
    filtered = ops_client.get(
        "/api/analytics/ops-dashboard?hostel_id=h-test-nilgiri&restaurant_id=r-deccan",
        headers=admin_h,
    )
    assert filtered.status_code == 200
    f_data = filtered.json()
    assert f_data["overview"]["total_active_hostels"] == 1
    assert len(f_data["restaurant_analytics"]["partners"]) == 1
    assert f_data["restaurant_analytics"]["partners"][0]["restaurant_id"] == "r-deccan"

    # 4. CSV download endpoint works
    csv_res = ops_client.get("/api/analytics/export-csv", headers=admin_h)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "Pilot 4-Week Retention" in csv_res.text
    assert "Student Savings (INR)" in csv_res.text
