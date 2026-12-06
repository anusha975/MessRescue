import asyncio
import io
import os
from datetime import date, datetime, timedelta, timezone
import jwt
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.v1.endpoints.menus import get_menu_extractor
from app.core.config import Settings, get_settings
from app.core.rate_limit import rate_limiter
from app.db.seed_hackathon_scenario import seed_hackathon_100_student_scenario
from app.db.session import Base, get_db
from app.main import app
from app.models.menu_models import MessMenuSlot, MessMenuUpload  # noqa: F401
from app.schemas.menu_schemas import DayMenuStructured, MealSlotEntry
from app.services.menu_extractor import ExtractionResult, MenuVisionExtractor

TEST_JWT_SECRET = "test-supabase-jwt-secret-must-be-at-least-32-bytes"
TEST_DB_URL = "sqlite+aiosqlite:///./test_hackathon_e2e.db"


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
    Image.new("RGB", (64, 64), color=(255, 240, 220)).save(buf, format="PNG")
    return buf.getvalue()


class SevenDayScenarioExtractor(MenuVisionExtractor):
    """Deterministic test extractor producing a realistic 7-day weekly hostel mess menu."""

    async def extract(self, file_bytes: bytes, filename: str, mime_type: str) -> ExtractionResult:
        days = [
            DayMenuStructured(
                day="Monday",
                breakfast=MealSlotEntry(items=["Aloo Paratha", "Curd"], category="vegetarian", confidence=0.95),
                lunch=MealSlotEntry(items=["Rajma", "Rice"], category="vegetarian", confidence=0.94),
                evening_snacks=MealSlotEntry(items=["Samosa", "Tea"], category="vegetarian", confidence=0.92),
                dinner=MealSlotEntry(items=["Tinda Masala", "Moong Dal", "Roti"], category="vegetarian", confidence=0.90),
            ),
            DayMenuStructured(
                day="Tuesday",
                breakfast=MealSlotEntry(items=["Idli", "Sambar"], category="vegetarian", confidence=0.95),
                lunch=MealSlotEntry(items=["Kadi Pakora", "Rice"], category="vegetarian", confidence=0.93),
                evening_snacks=MealSlotEntry(items=["Bhel Puri"], category="vegetarian", confidence=0.90),
                dinner=MealSlotEntry(items=["Paneer Butter Masala", "Egg Curry", "Naan"], category="non_vegetarian", confidence=0.96),
            ),
            DayMenuStructured(
                day="Wednesday",
                breakfast=MealSlotEntry(items=["Poha", "Bread Omelette"], category="non_vegetarian", confidence=0.95),
                lunch=MealSlotEntry(items=["Chole Bhature"], category="vegetarian", confidence=0.95),
                evening_snacks=MealSlotEntry(items=["Bread Pakora", "Tea"], category="vegetarian", confidence=0.90),
                dinner=MealSlotEntry(items=["Lauki Chana Dal", "Cabbage Matar", "Rice"], category="vegetarian", confidence=0.93),
            ),
            DayMenuStructured(
                day="Thursday",
                breakfast=MealSlotEntry(items=["Masala Dosa", "Chutney"], category="vegetarian", confidence=0.96),
                lunch=MealSlotEntry(items=["Aloo Matar", "Dal Fry"], category="vegetarian", confidence=0.91),
                evening_snacks=MealSlotEntry(items=["Kachori", "Coffee"], category="vegetarian", confidence=0.90),
                dinner=MealSlotEntry(items=["Veg Biryani", "Chicken Curry", "Raita"], category="non_vegetarian", confidence=0.96),
            ),
            DayMenuStructured(
                day="Friday",
                breakfast=MealSlotEntry(items=["Upma", "Boiled Eggs"], category="non_vegetarian", confidence=0.93),
                lunch=MealSlotEntry(items=["Soyabean Sabzi", "Roti"], category="vegetarian", confidence=0.89),
                evening_snacks=MealSlotEntry(items=["Bonda", "Tea"], category="vegetarian", confidence=0.90),
                dinner=MealSlotEntry(items=["Dal Tadka", "Aloo Palak", "Rice"], category="vegetarian", confidence=0.92),
            ),
            DayMenuStructured(
                day="Saturday",
                breakfast=MealSlotEntry(items=["Puri Bhaji", "Milk"], category="vegetarian", confidence=0.94),
                lunch=MealSlotEntry(items=["Khichdi", "Curd"], category="vegetarian", confidence=0.93),
                evening_snacks=MealSlotEntry(items=["Noodles", "Lemonade"], category="vegetarian", confidence=0.90),
                dinner=MealSlotEntry(items=["Chana Masala", "Puri", "Ice Cream"], category="vegetarian", confidence=0.95),
            ),
            DayMenuStructured(
                day="Sunday",
                breakfast=MealSlotEntry(items=["Chole Kulche", "Lassi"], category="vegetarian", confidence=0.97),
                lunch=MealSlotEntry(items=["Veg Pulao", "Papad"], category="vegetarian", confidence=0.94),
                evening_snacks=MealSlotEntry(items=["Veg Sandwich", "Tea"], category="vegetarian", confidence=0.92),
                dinner=MealSlotEntry(items=["Shahi Paneer", "Chicken Biryani", "Naan"], category="non_vegetarian", confidence=0.98),
            ),
        ]
        return ExtractionResult(
            days=days,
            extractor_provider="test_7day_vision_extractor",
            avg_confidence=0.94,
            raw_payload={"days": [d.model_dump() for d in days]},
            is_demo=True,
        )


@pytest.fixture()
def challenge_client():
    if os.path.exists("./test_hackathon_e2e.db"):
        os.remove("./test_hackathon_e2e.db")
    rate_limiter.clear()

    engine = create_async_engine(TEST_DB_URL, future=True)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def setup_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            summary = await seed_hackathon_100_student_scenario(db)
            assert summary == {"seeded": True, "students": 100, "hostels": 1, "restaurants": 3}

    asyncio.run(setup_db())

    async def override_db():
        async with SessionLocal() as session:
            yield session

    test_settings = Settings(
        DATABASE_URL=TEST_DB_URL,
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
        RATE_LIMIT_ENABLED=True,
        RATE_LIMIT_PER_MINUTE=300,
        RATE_LIMIT_SENSITIVE_PER_MINUTE=60,
    )
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_menu_extractor] = lambda: SevenDayScenarioExtractor(test_settings)

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    rate_limiter.clear()
    asyncio.run(engine.dispose())
    if os.path.exists("./test_hackathon_e2e.db"):
        os.remove("./test_hackathon_e2e.db")


def test_complete_11_step_innovation_challenge_journey(challenge_client):
    rep_h = {"Authorization": f"Bearer {make_jwt('u-hack-rep', 'rep@nilgiri.demo')}"}
    admin_h = {"Authorization": f"Bearer {make_jwt('u-hack-admin', 'admin@swiggy.demo')}"}
    partner_deccan_h = {"Authorization": f"Bearer {make_jwt('u-hack-partner-deccan', 'partner.deccan@nilgiri.demo')}"}

    # Steps 1 & 2: Hostel Rep uploads 7-day mess menu PNG -> AI extracts & structures -> verifies & publishes
    extract_res = challenge_client.post(
        "/api/v1/menus/extract",
        headers=rep_h,
        data={"week_start_date": "2026-12-07", "hostel_id": "h-hack-nilgiri"},
        files={"file": ("nilgiri_7day.png", make_png_bytes(), "image/png")},
    )
    assert extract_res.status_code == 201
    draft = extract_res.json()
    assert len(draft["days"]) == 7
    assert draft["requires_verification"] is True

    verify_res = challenge_client.put(
        f"/api/v1/menus/{draft['upload_id']}/verify",
        headers=rep_h,
        json={"days": draft["days"], "allow_warnings": True},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["extraction_status"] == "verified"

    # Steps 3 & 4: AI predicts Low/Medium/High skip risk across meals; high risk recommends backup batch
    low_pred = challenge_client.post(
        "/api/predictions/skip-risk",
        headers=rep_h,
        json={
            "hostel_id": "h-hack-nilgiri",
            "hostel_capacity": 100,
            "meal_type": "dinner",
            "day_of_week": "Tuesday",
            "menu_items": ["Paneer Butter Masala", "Egg Curry", "Naan"],
            "previous_meal_rating": 4.7,
            "historical_skip_count": 12,
            "student_preference_match": 0.92,
            "historical_backup_orders": 5,
        },
    )
    assert low_pred.status_code == 200
    assert low_pred.json()["skip_probability"] < 0.50

    high_pred = challenge_client.post(
        "/api/predictions/skip-risk",
        headers=rep_h,
        json={
            "hostel_id": "h-hack-nilgiri",
            "hostel_capacity": 100,
            "meal_type": "dinner",
            "day_of_week": "Wednesday",
            "menu_items": ["Lauki Chana Dal", "Cabbage Matar", "Rice"],
            "previous_meal_rating": 1.9,
            "historical_skip_count": 78,
            "student_preference_match": 0.15,
            "historical_backup_orders": 42,
        },
    )
    assert high_pred.status_code == 200
    high_body = high_pred.json()
    assert high_body["risk_level"] in ("Medium", "High")
    assert "backup" in high_body["recommendation"].lower() or high_body["skip_probability"] >= 0.45

    # Open multiple pooled batches across 3 partner restaurants & multiple delivery slots
    batch_specs = [
        ("r-hack-deccan", "8:15 PM", "Main Security Porch"),
        ("r-hack-wok", "8:30 PM", "Night Canteen Courtyard"),
        ("r-hack-tandoor", "8:45 PM", "Block B Lift Lobby"),
    ]
    batch_ids = {}
    for rid, slot, drop in batch_specs:
        b_res = challenge_client.post(
            "/api/batches",
            headers=rep_h,
            json={
                "restaurant_id": rid,
                "hostel_id": "h-hack-nilgiri",
                "meal_date": str(date(2026, 12, 9)),
                "meal_slot": "dinner",
                "delivery_slot": slot,
                "drop_point_label": drop,
                "min_orders_threshold": 3,
                "target_orders": 15,
                "max_capacity": 40,
                "base_solo_fee": 49.0,
                "cutoff_minutes_from_now": 45,
            },
        )
        assert b_res.status_code == 201
        batch_ids[rid] = b_res.json()["id"]

    # Step 5: Students browse partner restaurants via RBAC & MCP discovery
    stu1_h = {"Authorization": f"Bearer {make_jwt('u-hack-stu-001', 'student001@nilgiri.demo')}"}
    rest_list = challenge_client.get("/api/v1/restaurants", headers=stu1_h)
    assert rest_list.status_code == 200
    assert len(rest_list.json()) == 3

    # Steps 6, 7 & 8: 6 students join the SAME Deccan Handi batch & complete checkout; fee drops as pool grows
    observed_fees = []
    student_order_ids = []
    for idx in range(1, 7):
        stu_h = {"Authorization": f"Bearer {make_jwt(f'u-hack-stu-{idx:03d}', f'student{idx:03d}@nilgiri.demo')}"}
        cart_res = challenge_client.post(
            "/api/orders/cart",
            headers=stu_h,
            json={
                "restaurant_id": "r-hack-deccan",
                "batch_id": batch_ids["r-hack-deccan"],
                "delivery_slot": "8:15 PM",
                "drop_point_label": "Main Security Porch",
                "items": [
                    {
                        "dish_id": "dish-hack-biryani",
                        "dish_name": "Boneless Chicken Dum Biryani",
                        "restaurant_id": "r-hack-deccan",
                        "quantity": 1,
                        "unit_price": 229.0,
                    }
                ],
            },
        )
        assert cart_res.status_code == 200
        chk_res = challenge_client.post(
            "/api/orders/checkout",
            headers=stu_h,
            json={"batch_id": batch_ids["r-hack-deccan"], "payment_method": "sandbox_upi_sim"},
        )
        assert chk_res.status_code == 200
        cdata = chk_res.json()
        observed_fees.append(cdata["delivery_fee"])
        student_order_ids.append(cdata["id"])

    # Pooled delivery fee drops as orders climb from 1 -> 6
    assert observed_fees[0] > observed_fees[-1]

    # Step 9 & 10: Restaurant Partner receives consolidated demand & advances status -> Order tracking updates
    partner_orders = challenge_client.get("/api/orders", headers=partner_deccan_h)
    assert partner_orders.status_code == 200
    assert len(partner_orders.json()) == 6

    for next_status in ["Batch confirmed", "Restaurant accepted", "Preparing", "Ready for pickup", "Dispatched", "Delivered"]:
        adv = challenge_client.patch(
            f"/api/orders/{student_order_ids[0]}/status",
            headers=partner_deccan_h,
            json={"next_status": next_status},
        )
        assert adv.status_code == 200

    tracked = challenge_client.get(f"/api/orders/{student_order_ids[0]}", headers=stu1_h)
    assert tracked.status_code == 200
    assert tracked.json()["status"] == "Delivered"

    # Step 11: Swiggy Operations Dashboard displays 100 students, consolidated demand, savings & predictions
    ops = challenge_client.get("/api/v1/analytics/ops-dashboard", headers=admin_h)
    assert ops.status_code == 200
    ops_body = ops.json()
    assert ops_body["overview"]["total_active_hostels"] == 1
    assert ops_body["overview"]["registered_students"] == 100
    assert ops_body["overview"]["total_pooled_orders"] == 6
    assert ops_body["financial_analytics"]["student_savings_total"] > 0
