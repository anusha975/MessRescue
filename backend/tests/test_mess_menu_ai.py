import asyncio
import io
import os
from datetime import datetime, timedelta, timezone
import jwt
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.v1.endpoints.menus import get_menu_extractor
from app.core.config import Settings, get_settings
from app.db.session import Base, get_db
from app.main import app
from app.models.auth_models import Hostel, HostelMember, User, UserRoleAssignment
from app.models.menu_models import MessMenuSlot, MessMenuUpload  # noqa: F401
from app.schemas.menu_schemas import DayMenuStructured, MealSlotEntry
from app.services.menu_extractor import ExtractionResult, MenuVisionExtractor
from app.services.menu_validator import validate_weekly_menu

TEST_JWT_SECRET = "test-supabase-jwt-secret-must-be-at-least-32-bytes"
TEST_DB_URL = "sqlite+aiosqlite:///./test_menu_ai.db"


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


class MockVisionMenuExtractor(MenuVisionExtractor):
    async def extract(self, file_bytes: bytes, filename: str, mime_type: str) -> ExtractionResult:
        days = [
            DayMenuStructured(
                day="Monday",
                breakfast=MealSlotEntry(items=["Aloo Paratha", "Curd"], category="vegetarian", confidence=0.96),
                lunch=MealSlotEntry(items=["Rajma", "Rice", "Salad"], category="vegetarian", confidence=0.95),
                evening_snacks=MealSlotEntry(items=["Samosa", "Tea"], category="vegetarian", confidence=0.92),
                dinner=MealSlotEntry(items=["Rice", "Dal", "Vegetable Curry"], category="vegetarian", confidence=0.94),
            ),
            DayMenuStructured(
                day="Tuesday",
                breakfast=MealSlotEntry(items=["Idli", "Sambar"], category="vegetarian", confidence=0.94),
                lunch=MealSlotEntry(items=["Kadi", "Rice"], category="vegetarian", confidence=0.91),
                evening_snacks=MealSlotEntry(items=["Bhel"], category="vegetarian", confidence=0.89),
                # Intentional category mismatch: Chicken Curry marked vegetarian
                dinner=MealSlotEntry(items=["Paneer", "Chicken Curry", "Roti"], category="vegetarian", confidence=0.81),
            ),
            DayMenuStructured(
                day="Wednesday",
                breakfast=MealSlotEntry(items=["Poha", "Bread Omelette"], category="non_vegetarian", confidence=0.95),
                lunch=MealSlotEntry(items=["Chole Bhature"], category="vegetarian", confidence=0.94),
                evening_snacks=MealSlotEntry(items=["Bread Pakora"], category="vegetarian", confidence=0.88),
                # Intentional duplicate dish: Rice repeated
                dinner=MealSlotEntry(items=["Rice", "Dal", "Rice"], category="vegetarian", confidence=0.85),
            ),
            # Thursday..Sunday omitted to test missing_days detection
        ]
        return ExtractionResult(
            days=days,
            extractor_provider="mock_vision_llm",
            avg_confidence=0.90,
            raw_payload={"days": [d.model_dump() for d in days]},
            is_demo=True,
        )


@pytest.fixture()
def menu_client():
    if os.path.exists("./test_menu_ai.db"):
        os.remove("./test_menu_ai.db")

    engine = create_async_engine(TEST_DB_URL, future=True)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def init_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            db.add_all([
                Hostel(id="h-nlg", name="Nilgiri Hostel", code="NLG-AB", student_capacity=480, is_demo=True),
                Hostel(id="h-shy", name="Sahyadri Hostel", code="SHY-02", student_capacity=360, is_demo=True),
                User(id="u-rep", email="rep@nlg.edu", full_name="Nilgiri Rep", active_role="hostel_rep"),
                User(id="u-stu-nlg", email="stu@nlg.edu", full_name="Nilgiri Student", active_role="student"),
                User(id="u-stu-shy", email="stu@shy.edu", full_name="Sahyadri Student", active_role="student"),
                UserRoleAssignment(user_id="u-rep", role="hostel_rep", hostel_id="h-nlg", is_primary=True),
                UserRoleAssignment(user_id="u-stu-nlg", role="student", hostel_id="h-nlg", is_primary=True),
                UserRoleAssignment(user_id="u-stu-shy", role="student", hostel_id="h-shy", is_primary=True),
                HostelMember(hostel_id="h-nlg", user_id="u-rep", member_role="hostel_rep"),
                HostelMember(hostel_id="h-nlg", user_id="u-stu-nlg", member_role="student"),
                HostelMember(hostel_id="h-shy", user_id="u-stu-shy", member_role="student"),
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
    app.dependency_overrides[get_menu_extractor] = lambda: MockVisionMenuExtractor(test_settings)

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    asyncio.run(engine.dispose())
    if os.path.exists("./test_menu_ai.db"):
        os.remove("./test_menu_ai.db")


def test_validator_detects_missing_days_duplicates_and_category_mismatch():
    days = [
        DayMenuStructured(
            day="Monday",
            dinner=MealSlotEntry(items=["Rice", "Chicken Tikka", "Rice"], category="vegetarian"),
        ),
        DayMenuStructured(
            day="Tuesday",
            lunch=MealSlotEntry(items=["Rajma", "Rice"], category="vegetarian"),
        ),
        DayMenuStructured(
            day="Wednesday",
            lunch=MealSlotEntry(items=["Rajma", "Rice"], category="vegetarian"),
        ),
        DayMenuStructured(
            day="Thursday",
            lunch=MealSlotEntry(items=["Rajma", "Rice"], category="vegetarian"),
        ),
    ]
    report = validate_weekly_menu(days)
    assert report.has_errors is True
    assert "Friday" in report.missing_days
    assert "Sunday" in report.missing_days
    assert "Monday:dinner:Rice" in report.duplicate_dishes
    assert "Monday:dinner" in report.category_mismatches
    assert any(i.code == "REPEATED_MEAL_ACROSS_DAYS" for i in report.issues)


def test_extract_requires_verification_before_student_visibility(menu_client):
    rep_headers = {"Authorization": f"Bearer {make_jwt('u-rep', 'rep@nlg.edu')}"}
    stu_headers = {"Authorization": f"Bearer {make_jwt('u-stu-nlg', 'stu@nlg.edu')}"}
    other_stu_headers = {"Authorization": f"Bearer {make_jwt('u-stu-shy', 'stu@shy.edu')}"}

    # 1. Student cannot upload menus
    forbidden = menu_client.post(
        "/api/v1/menus/extract",
        headers=stu_headers,
        data={"week_start_date": "2026-11-30"},
        files={"file": ("menu.png", make_png_bytes(), "image/png")},
    )
    assert forbidden.status_code == 403

    # 2. Unsupported extension rejected
    bad_file = menu_client.post(
        "/api/v1/menus/extract",
        headers=rep_headers,
        data={"week_start_date": "2026-11-30"},
        files={"file": ("menu.txt", b"hello", "text/plain")},
    )
    assert bad_file.status_code == 400

    # 3. Hostel Rep extracts PNG menu -> saved as unverified draft with validation flags
    ext_res = menu_client.post(
        "/api/v1/menus/extract",
        headers=rep_headers,
        data={"week_start_date": "2026-11-30"},
        files={"file": ("weekly_menu.png", make_png_bytes(), "image/png")},
    )
    assert ext_res.status_code == 201
    body = ext_res.json()
    assert body["extraction_status"] == "extracted"
    assert body["requires_verification"] is True
    assert body["days"][0]["day"] == "Monday"
    assert body["days"][0]["dinner"]["items"] == ["Rice", "Dal", "Vegetable Curry"]
    assert body["days"][0]["dinner"]["category"] == "vegetarian"

    report = body["validation_report"]
    assert report["has_errors"] is True
    assert "Sunday" in report["missing_days"]
    assert "Tuesday:dinner" in report["category_mismatches"]
    assert "Wednesday:dinner:Rice" in report["duplicate_dishes"]

    upload_id = body["upload_id"]

    # 4. Students MUST NOT see unverified extracted menus
    stu_before = menu_client.get("/api/v1/menus", headers=stu_headers)
    assert stu_before.status_code == 200
    assert stu_before.json()["status"] == "empty"
    assert stu_before.json()["slots"] == []

    # 5. Attempting to verify while errors remain is blocked (422)
    blocked_verify = menu_client.put(
        f"/api/v1/menus/{upload_id}/verify",
        headers=rep_headers,
        json={"days": body["days"], "allow_warnings": True},
    )
    assert blocked_verify.status_code == 422

    # 6. Rep edits & fixes errors + adds missing days, then verifies & publishes
    fixed_days = body["days"]
    fixed_days[1]["dinner"]["category"] = "non_vegetarian"
    fixed_days[2]["dinner"]["items"] = ["Rice", "Dal", "Lauki Sabzi"]
    extra_menus = {
        "Thursday": (["Masala Dosa", "Sambar"], ["Aloo Matar", "Roti"], ["Cutlet", "Coffee"], ["Veg Biryani", "Raita"]),
        "Friday": (["Upma", "Tea"], ["Soyabean", "Rice"], ["Bonda", "Tea"], ["Dal Tadka", "Jeera Rice"]),
        "Saturday": (["Puri Bhaji", "Milk"], ["Khichdi", "Curd"], ["Maggi", "Iced Tea"], ["Chana Masala", "Puri"]),
        "Sunday": (["Chole Kulche", "Lassi"], ["Veg Pulao", "Papad"], ["Sandwich", "Juice"], ["Shahi Paneer", "Naan"]),
    }
    for missing_day, (b, l, s, d) in extra_menus.items():
        fixed_days.append(
            {
                "day": missing_day,
                "breakfast": {"items": b, "category": "vegetarian", "confidence": 1.0},
                "lunch": {"items": l, "category": "vegetarian", "confidence": 1.0},
                "evening_snacks": {"items": s, "category": "vegetarian", "confidence": 1.0},
                "dinner": {"items": d, "category": "vegetarian", "confidence": 1.0},
            }
        )

    verify_res = menu_client.put(
        f"/api/v1/menus/{upload_id}/verify",
        headers=rep_headers,
        json={"days": fixed_days, "allow_warnings": True},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["extraction_status"] == "verified"
    assert verify_res.json()["requires_verification"] is False
    assert verify_res.json()["validation_report"]["is_valid"] is True

    # 7. Now Nilgiri Student sees the verified weekly menu!
    stu_after = menu_client.get("/api/v1/menus", headers=stu_headers)
    assert stu_after.status_code == 200
    assert stu_after.json()["status"] == "verified"
    assert len(stu_after.json()["days"]) == 7

    # 8. Sahyadri student cannot read Nilgiri menu (403)
    cross_hostel = menu_client.get("/api/v1/menus?hostel_id=h-nlg", headers=other_stu_headers)
    assert cross_hostel.status_code == 403
