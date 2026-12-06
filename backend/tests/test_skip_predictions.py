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
from app.ml.dataset_builder import generate_simulated_meal_history
from app.ml.train_models import chronological_split, train_and_evaluate
from app.models.auth_models import Hostel, HostelMember, User, UserRoleAssignment
from app.models.prediction_models import SkipPredictionRecord  # noqa: F401

TEST_JWT_SECRET = "test-supabase-jwt-secret-must-be-at-least-32-bytes"
TEST_DB_URL = "sqlite+aiosqlite:///./test_predictions.db"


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
def pred_client():
    if os.path.exists("./test_predictions.db"):
        os.remove("./test_predictions.db")

    engine = create_async_engine(TEST_DB_URL, future=True)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def init_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            db.add_all([
                Hostel(id="hostel-nilgiri", name="Nilgiri Hostel", code="NLG-AB", student_capacity=480, is_demo=True),
                Hostel(id="hostel-sahyadri", name="Sahyadri Hostel", code="SHY-02", student_capacity=360, is_demo=True),
                User(id="u-stu", email="stu@nlg.edu", full_name="Nilgiri Student", active_role="student"),
                User(id="u-rep", email="rep@nlg.edu", full_name="Nilgiri Rep", active_role="hostel_rep"),
                User(id="u-partner", email="partner@rest.com", full_name="Partner", active_role="restaurant_partner"),
                User(id="u-admin", email="admin@swiggy.com", full_name="Ops Admin", active_role="ops_admin"),
                UserRoleAssignment(user_id="u-stu", role="student", hostel_id="hostel-nilgiri", is_primary=True),
                UserRoleAssignment(user_id="u-rep", role="hostel_rep", hostel_id="hostel-nilgiri", is_primary=True),
                UserRoleAssignment(user_id="u-partner", role="restaurant_partner", restaurant_id="rest-1", is_primary=True),
                UserRoleAssignment(user_id="u-admin", role="ops_admin", is_primary=True),
                HostelMember(hostel_id="hostel-nilgiri", user_id="u-stu", member_role="student"),
            ])
            await db.commit()

    asyncio.run(init_db())

    async def override_db():
        async with SessionLocal() as session:
            yield session

    test_settings = Settings(
        DATABASE_URL=TEST_DB_URL,
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
    )
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    asyncio.run(engine.dispose())
    if os.path.exists("./test_predictions.db"):
        os.remove("./test_predictions.db")


def test_chronological_split_and_no_data_leakage():
    df = generate_simulated_meal_history(weeks=12, seed=7)
    train_df, test_df, _ = chronological_split(df, train_fraction=0.75)

    # Strictly chronological out-of-time split
    assert train_df["meal_date"].max() < test_df["meal_date"].min()

    # First observation per (hostel, slot) must use prior default 0.38, never its own target
    first_row = df.iloc[0]
    assert first_row["historical_skip_rate"] == 0.38


def test_model_comparison_evaluation_metrics():
    report = train_and_evaluate(weeks=16, save_artifacts=True)
    model_names = [m["model_name"] for m in report["models"]]
    assert model_names == ["Logistic Regression", "Random Forest", "Gradient Boosting"]
    for m in report["models"]:
        assert 0.0 <= m["precision"] <= 1.0
        assert 0.0 <= m["recall"] <= 1.0
        assert 0.0 <= m["f1_score"] <= 1.0
        assert 0.5 <= m["roc_auc"] <= 1.0
        assert len(m["confusion_matrix"]) == 2
        assert len(m["confusion_matrix"][0]) == 2


def test_skip_risk_endpoint_history_and_rbac(pred_client):
    stu_headers = {"Authorization": f"Bearer {make_jwt('u-stu', 'stu@nlg.edu')}"}
    rep_headers = {"Authorization": f"Bearer {make_jwt('u-rep', 'rep@nlg.edu')}"}
    partner_headers = {"Authorization": f"Bearer {make_jwt('u-partner', 'partner@rest.com')}"}
    admin_headers = {"Authorization": f"Bearer {make_jwt('u-admin', 'admin@swiggy.com')}"}

    # 1. High-risk meal prediction via POST /api/predictions/skip-risk
    high_res = pred_client.post(
        "/api/predictions/skip-risk",
        headers=stu_headers,
        json={
            "hostel_id": "hostel-nilgiri",
            "hostel_capacity": 480,
            "day_of_week": "Monday",
            "meal_type": "dinner",
            "menu_items": ["Lauki Chana Dal", "Plain Rice", "Cabbage Matar", "Roti"],
            "previous_meal_rating": 2.0,
            "historical_skip_count": 210,
            "student_preference_match": 0.42,
            "weather": "rainy",
            "historical_backup_orders": 38,
        },
    )
    assert high_res.status_code == 200
    high_body = high_res.json()
    assert high_body["meal"] == "Monday Dinner"
    assert high_body["risk_level"] == "High"
    assert high_body["skip_probability"] >= 0.65
    assert high_body["predicted_demand"] > 0
    assert high_body["recommendation"] == "Open backup meal batch"
    assert "recommended_batch_opening_time" in high_body

    # 2. Low-risk meal prediction comparison
    low_res = pred_client.post(
        "/api/predictions/skip-risk",
        headers=stu_headers,
        json={
            "hostel_id": "hostel-nilgiri",
            "hostel_capacity": 480,
            "day_of_week": "Sunday",
            "meal_type": "dinner",
            "menu_items": ["Chicken Biryani", "Paneer Butter Masala", "Raita"],
            "previous_meal_rating": 4.8,
            "historical_skip_count": 35,
            "student_preference_match": 0.92,
            "weather": "clear",
            "historical_backup_orders": 8,
        },
    )
    assert low_res.status_code == 200
    assert low_res.json()["skip_probability"] < high_body["skip_probability"]
    assert low_res.json()["risk_level"] == "Low"

    # 3. Prediction history saved with predicted separated from actuals
    hist_res = pred_client.get("/api/predictions/history", headers=stu_headers)
    assert hist_res.status_code == 200
    items = hist_res.json()
    assert len(items) == 2
    assert items[0]["actual_skip_count"] is None

    # 4. Hostel Rep records observed actuals post-meal
    pred_id = high_body["prediction_id"]
    actual_res = pred_client.patch(
        f"/api/predictions/{pred_id}/actuals",
        headers=rep_headers,
        json={"actual_skip_count": 204, "actual_backup_orders": 41},
    )
    assert actual_res.status_code == 200
    assert actual_res.json()["actual_skip_count"] == 204
    assert actual_res.json()["actual_backup_orders"] == 41

    # 5. Evaluation report endpoint returns LR, RF, GB metrics
    eval_res = pred_client.get("/api/predictions/evaluation", headers=admin_headers)
    assert eval_res.status_code == 200
    assert len(eval_res.json()["models"]) == 3

    # 6. RBAC checks
    assert pred_client.post(
        "/api/predictions/skip-risk",
        headers=stu_headers,
        json={"hostel_id": "hostel-sahyadri", "menu_items": ["Dal", "Rice"]},
    ).status_code == 403
    assert pred_client.post(
        "/api/predictions/skip-risk",
        headers=partner_headers,
        json={"hostel_id": "hostel-nilgiri", "menu_items": ["Dal", "Rice"]},
    ).status_code == 403
    assert pred_client.post("/api/predictions/retrain", headers=stu_headers).status_code == 403
