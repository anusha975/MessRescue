import asyncio
import os
from datetime import date, datetime, timedelta, timezone
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.v1.endpoints.assistant import get_assistant_service
from app.core.config import Settings, get_settings
from app.db.session import Base, get_db
from app.main import app
from app.models.assistant_models import AssistantMessageRecord, RestaurantMenuItemRecord  # noqa: F401
from app.models.auth_models import Hostel, HostelMember, Restaurant, User, UserRoleAssignment
from app.models.batch_models import PooledBatchRecord
from app.services.food_assistant import FoodAssistantService, parse_query_deterministic

TEST_JWT_SECRET = "test-supabase-jwt-secret-must-be-at-least-32-bytes"
TEST_DB_URL = "sqlite+aiosqlite:///./test_assistant.db"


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


class FailingLlmAssistantService(FoodAssistantService):
    """Simulates LLM outage to verify seamless deterministic fallback without hallucinations."""

    async def interpret_query(self, query: str):
        try:
            raise RuntimeError("Simulated Gemini outage")
        except Exception:
            return parse_query_deterministic(query), "deterministic_fallback", True


@pytest.fixture()
def assistant_client():
    if os.path.exists("./test_assistant.db"):
        os.remove("./test_assistant.db")

    engine = create_async_engine(TEST_DB_URL, future=True)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def init_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            db.add_all([
                Hostel(id="h-nlg", name="Nilgiri Hostel", code="NLG-AB", student_capacity=480, is_demo=True),
                Restaurant(id="r-tandoor", name="Dilli Tandoor & Thali Co.", cuisines=["North Indian"], base_solo_delivery_fee=40.0, is_active=True, is_demo=True),
                Restaurant(id="r-protein", name="BowlCraft Macro Kitchen", cuisines=["Healthy"], base_solo_delivery_fee=45.0, is_active=True, is_demo=True),
                Restaurant(id="r-inactive", name="Closed Kitchen", cuisines=["Fast Food"], is_active=False, is_demo=True),
                User(id="u-stu", email="stu@nlg.edu", full_name="Aarav Student", active_role="student"),
                UserRoleAssignment(user_id="u-stu", role="student", hostel_id="h-nlg", is_primary=True),
                HostelMember(hostel_id="h-nlg", user_id="u-stu", member_role="student"),
            ])

            items = [
                RestaurantMenuItemRecord(
                    id="item-curd-rice",
                    restaurant_id="r-tandoor",
                    name="Curd Rice",
                    description="Soothing tempered yogurt rice, mild on stomach",
                    price=70.0,
                    is_veg=True,
                    spice_level="mild",
                    dietary_tags=["budget", "comfort"],
                    is_available=True,
                    is_demo=True,
                ),
                RestaurantMenuItemRecord(
                    id="item-veg-meals",
                    restaurant_id="r-tandoor",
                    name="Veg Meals",
                    description="Homestyle dal, sabzi, 2 rotis, rice and curd",
                    price=90.0,
                    is_veg=True,
                    spice_level="mild",
                    dietary_tags=["budget", "comfort"],
                    is_available=True,
                    is_demo=True,
                ),
                RestaurantMenuItemRecord(
                    id="item-paneer-rice",
                    restaurant_id="r-tandoor",
                    name="Paneer Rice",
                    description="Mild spiced cottage cheese pulao bowl",
                    price=105.0,
                    is_veg=True,
                    spice_level="mild",
                    dietary_tags=["budget", "high_protein"],
                    is_available=True,
                    is_demo=True,
                ),
                RestaurantMenuItemRecord(
                    id="item-spicy-chicken",
                    restaurant_id="r-tandoor",
                    name="Fiery Andhra Chicken Bowl",
                    description="Extra spicy green chilli chicken curry rice",
                    price=180.0,
                    is_veg=False,
                    spice_level="spicy",
                    dietary_tags=["high_protein"],
                    is_available=True,
                    is_demo=True,
                ),
                RestaurantMenuItemRecord(
                    id="item-protein-bowl",
                    restaurant_id="r-protein",
                    name="Peri-Peri Chicken Quinoa Bowl",
                    description="44g protein macro bowl",
                    price=239.0,
                    is_veg=False,
                    spice_level="medium",
                    dietary_tags=["high_protein", "low_oil", "dairy_free"],
                    is_available=True,
                    is_demo=True,
                ),
                RestaurantMenuItemRecord(
                    id="item-unavail",
                    restaurant_id="r-tandoor",
                    name="Out of Stock Mini Thali",
                    price=85.0,
                    is_veg=True,
                    spice_level="mild",
                    is_available=False,
                    is_demo=True,
                ),
                RestaurantMenuItemRecord(
                    id="item-closed-rest",
                    restaurant_id="r-inactive",
                    name="Closed Kitchen Veg Rice",
                    price=60.0,
                    is_veg=True,
                    spice_level="mild",
                    is_available=True,
                    is_demo=True,
                ),
            ]
            db.add_all(items)

            now = datetime.now(timezone.utc)
            db.add_all([
                PooledBatchRecord(
                    id="b-tandoor-815",
                    restaurant_id="r-tandoor",
                    hostel_id="h-nlg",
                    meal_date=date(2026, 12, 3),
                    meal_slot="dinner",
                    delivery_slot="8:15 PM",
                    drop_point_label="Main Security Porch",
                    status="Filling",
                    current_order_count=14,
                    base_solo_fee=40.0,
                    current_fee_per_order=12.0,
                    cutoff_at=now + timedelta(minutes=30),
                    is_demo=True,
                ),
                PooledBatchRecord(
                    id="b-protein-900",
                    restaurant_id="r-protein",
                    hostel_id="h-nlg",
                    meal_date=date(2026, 12, 3),
                    meal_slot="dinner",
                    delivery_slot="9:00 PM",
                    drop_point_label="Main Security Porch",
                    status="Filling",
                    current_order_count=6,
                    base_solo_fee=45.0,
                    current_fee_per_order=25.0,
                    cutoff_at=now + timedelta(minutes=60),
                    is_demo=True,
                ),
            ])
            await db.commit()

    asyncio.run(init_db())

    async def override_db():
        async with SessionLocal() as session:
            yield session

    test_settings = Settings(DATABASE_URL=TEST_DB_URL, SUPABASE_JWT_SECRET=TEST_JWT_SECRET)
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_assistant_service] = lambda: FailingLlmAssistantService(test_settings)

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    asyncio.run(engine.dispose())
    if os.path.exists("./test_assistant.db"):
        os.remove("./test_assistant.db")


def test_veg_under_110_no_spice_with_fallback(assistant_client):
    headers = {"Authorization": f"Bearer {make_jwt('u-stu', 'stu@nlg.edu')}"}
    res = assistant_client.post(
        "/api/assistant/recommend",
        headers=headers,
        json={"query": "I need vegetarian food under ₹110, without much spice."},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["fallback_used"] is True
    assert body["parser_source"] == "deterministic_fallback"
    assert body["extracted_constraints"]["max_budget"] == 110.0
    assert body["extracted_constraints"]["is_veg"] is True
    assert body["extracted_constraints"]["spice_level"] == "mild"

    names = {r["dish_name"] for r in body["recommendations"]}
    assert names == {"Curd Rice", "Veg Meals", "Paneer Rice"}
    # Unavailable items and closed restaurants are never invented/returned
    assert "Out of Stock Mini Thali" not in names
    assert "Closed Kitchen Veg Rice" not in names
    assert all(r["batch_id"] == "b-tandoor-815" and r["estimated_pooled_fee"] == 12.0 for r in body["recommendations"])


def test_high_protein_and_delivery_time_and_no_hallucination(assistant_client):
    headers = {"Authorization": f"Bearer {make_jwt('u-stu', 'stu@nlg.edu')}"}

    # 1. High-protein query
    hp = assistant_client.post(
        "/api/assistant/recommend",
        headers=headers,
        json={"query": "I want high-protein food."},
    )
    assert hp.status_code == 200
    hp_names = {r["dish_name"] for r in hp.json()["recommendations"]}
    assert "Peri-Peri Chicken Quinoa Bowl" in hp_names
    assert "Curd Rice" not in hp_names

    # 2. Deliver before 8:30 PM -> excludes 9:00 PM BowlCraft batch
    early = assistant_client.post(
        "/api/assistant/recommend",
        headers=headers,
        json={"query": "I need dinner delivered before 8:30 PM."},
    )
    assert early.status_code == 200
    slots = {r["delivery_slot"] for r in early.json()["recommendations"]}
    assert slots == {"8:15 PM"}

    # 3. Impossible budget -> returns 0 items cleanly without fabricating
    empty = assistant_client.post(
        "/api/assistant/recommend",
        headers=headers,
        json={"query": "I want vegetarian food under ₹15."},
    )
    assert empty.status_code == 200
    assert empty.json()["recommendations"] == []
    assert empty.json()["total_matches"] == 0
