import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.core.deps import get_supabase_client
from app.db.session import Base, get_db
from app.main import app
from app.models.auth_models import (
    Hostel,
    HostelMember,
    Order,
    Restaurant,
    User,
    UserRoleAssignment,
)

TEST_JWT_SECRET = "test-supabase-jwt-secret-must-be-at-least-32-bytes"
TEST_DB_URL = "sqlite+aiosqlite:///./test_auth_rbac.db"


def make_test_jwt(user_id: str, email: str, expired: bool = False) -> str:
    now = datetime.now(timezone.utc)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(hours=1)
    payload = {
        "sub": user_id,
        "email": email,
        "aud": "authenticated",
        "exp": int(exp.timestamp()),
        "iat": int(now.timestamp()),
    }
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


class MockSupabaseAuthClient:
    """In-memory mock of Supabase GoTrue Auth for deterministic RBAC & flow testing."""

    def __init__(self, users_by_email: Dict[str, Dict[str, Any]]):
        self.users_by_email = users_by_email
        self.reset_requests: list[str] = []

    async def sign_up_student(
        self,
        email: str,
        password: str,
        full_name: str,
        hostel_id: str,
        room_number: Optional[str] = None,
    ) -> Dict[str, Any]:
        user_id = f"supa-{len(self.users_by_email) + 100}"
        self.users_by_email[email] = {
            "id": user_id,
            "email": email,
            "password": password,
            "full_name": full_name,
        }
        token = make_test_jwt(user_id, email)
        return {
            "user": {"id": user_id, "email": email},
            "session": {
                "access_token": token,
                "refresh_token": f"refresh-{user_id}",
                "expires_in": 3600,
            },
        }

    async def sign_in_with_password(self, email: str, password: str) -> Dict[str, Any]:
        record = self.users_by_email.get(email)
        if not record or record["password"] != password:
            from fastapi import HTTPException

            raise HTTPException(status_code=401, detail="Invalid login credentials.")
        token = make_test_jwt(record["id"], email)
        return {
            "access_token": token,
            "refresh_token": f"refresh-{record['id']}",
            "expires_in": 3600,
            "user": {"id": record["id"], "email": email},
        }

    async def refresh_session(self, refresh_token: str) -> Dict[str, Any]:
        user_id = refresh_token.replace("refresh-", "")
        return {
            "access_token": make_test_jwt(user_id, "refreshed@messrescue.demo"),
            "refresh_token": refresh_token,
            "expires_in": 3600,
        }

    async def send_password_reset(self, email: str, redirect_to: Optional[str] = None) -> Dict[str, Any]:
        self.reset_requests.append(email)
        return {}

    async def sign_out(self, access_token: str) -> None:
        return None


@pytest.fixture()
def test_client():
    import asyncio

    if os.path.exists("./test_auth_rbac.db"):
        os.remove("./test_auth_rbac.db")

    engine = create_async_engine(TEST_DB_URL, future=True)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    mock_accounts = {
        "student1@messrescue.demo": {"id": "u-student-1", "password": "Password123!"},
        "student2@messrescue.demo": {"id": "u-student-2", "password": "Password123!"},
        "rep@messrescue.demo": {"id": "u-rep-nlg", "password": "Password123!"},
        "partner@messrescue.demo": {"id": "u-partner-deccan", "password": "Password123!"},
        "admin@messrescue.demo": {"id": "u-admin", "password": "Password123!"},
    }
    mock_supa = MockSupabaseAuthClient(mock_accounts)

    async def setup_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with SessionLocal() as db:
            h1 = Hostel(id="h-nilgiri", name="Nilgiri Hostel", code="NLG-AB", student_capacity=480, is_demo=True)
            h2 = Hostel(id="h-sahyadri", name="Sahyadri Residency", code="SHY-02", student_capacity=360, is_demo=True)
            r1 = Restaurant(id="r-deccan", name="Deccan Handi & Biryani", cuisines=["Hyderabadi"], is_demo=True)
            r2 = Restaurant(id="r-wok", name="Wok & Roll Express", cuisines=["Pan-Asian"], is_demo=True)
            db.add_all([h1, h2, r1, r2])

            users = [
                User(id="u-student-1", email="student1@messrescue.demo", full_name="Aarav Student", active_role="student"),
                User(id="u-student-2", email="student2@messrescue.demo", full_name="Riya Sahyadri", active_role="student"),
                User(id="u-rep-nlg", email="rep@messrescue.demo", full_name="Kabir Hostel Rep", active_role="hostel_rep"),
                User(id="u-partner-deccan", email="partner@messrescue.demo", full_name="Deccan Kitchen Manager", active_role="restaurant_partner"),
                User(id="u-admin", email="admin@messrescue.demo", full_name="Swiggy Ops Admin", active_role="ops_admin"),
            ]
            db.add_all(users)

            roles = [
                UserRoleAssignment(user_id="u-student-1", role="student", hostel_id="h-nilgiri", is_primary=True),
                UserRoleAssignment(user_id="u-student-2", role="student", hostel_id="h-sahyadri", is_primary=True),
                UserRoleAssignment(user_id="u-rep-nlg", role="hostel_rep", hostel_id="h-nilgiri", is_primary=True),
                UserRoleAssignment(user_id="u-partner-deccan", role="restaurant_partner", restaurant_id="r-deccan", is_primary=True),
                UserRoleAssignment(user_id="u-admin", role="ops_admin", is_primary=True),
            ]
            db.add_all(roles)

            members = [
                HostelMember(hostel_id="h-nilgiri", user_id="u-student-1", room_number="B-214", member_role="student"),
                HostelMember(hostel_id="h-sahyadri", user_id="u-student-2", room_number="S-105", member_role="student"),
                HostelMember(hostel_id="h-nilgiri", user_id="u-rep-nlg", room_number="A-101", member_role="hostel_rep"),
            ]
            db.add_all(members)

            orders = [
                Order(id="o-1", order_code="MR-1001", student_id="u-student-1", hostel_id="h-nilgiri", restaurant_id="r-deccan", subtotal=229, delivery_fee=12, is_demo=True),
                Order(id="o-2", order_code="MR-1002", student_id="u-student-2", hostel_id="h-sahyadri", restaurant_id="r-wok", subtotal=165, delivery_fee=25, is_demo=True),
            ]
            db.add_all(orders)
            await db.commit()

    asyncio.run(setup_db())

    async def override_get_db():
        async with SessionLocal() as session:
            yield session

    def override_settings():
        return Settings(
            DATABASE_URL=TEST_DB_URL,
            SUPABASE_URL="https://mock.supabase.co",
            SUPABASE_ANON_KEY="mock-anon",
            SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_settings
    app.dependency_overrides[get_supabase_client] = lambda: mock_supa

    with TestClient(app) as client:
        yield client, mock_supa

    app.dependency_overrides.clear()
    asyncio.run(engine.dispose())
    if os.path.exists("./test_auth_rbac.db"):
        os.remove("./test_auth_rbac.db")


def test_student_registration_with_hostel_selection(test_client):
    client, _ = test_client
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "newstudent@messrescue.demo",
            "password": "StrongPassword1!",
            "full_name": "Meera Nair",
            "hostel_id": "h-nilgiri",
            "room_number": "C-302",
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["user"]["role"] == "student"
    assert data["user"]["hostel_id"] == "h-nilgiri"
    assert data["user"]["room_number"] == "C-302"
    assert data["user"]["redirect_path"] == "/student"
    assert data["access_token"] is not None

    # Profile update flow
    patch_res = client.patch(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
        json={"dietary_preferences": ["Pure Veg", "High Protein"], "room_number": "C-305"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["room_number"] == "C-305"
    assert patch_res.json()["dietary_preferences"] == ["Pure Veg", "High Protein"]


def test_all_four_role_logins_and_redirect_paths(test_client):
    client, _ = test_client
    cases = [
        ("student1@messrescue.demo", "student", "/student"),
        ("rep@messrescue.demo", "hostel_rep", "/hostel-rep"),
        ("partner@messrescue.demo", "restaurant_partner", "/restaurant-dashboard"),
        ("admin@messrescue.demo", "ops_admin", "/ops-dashboard"),
    ]
    for email, expected_role, expected_redirect in cases:
        res = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "Password123!", "expected_role": expected_role},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["user"]["role"] == expected_role
        assert body["user"]["redirect_path"] == expected_redirect

    # Cross-role portal mismatch is rejected
    mismatch = client.post(
        "/api/v1/auth/login",
        json={"email": "student1@messrescue.demo", "password": "Password123!", "expected_role": "ops_admin"},
    )
    assert mismatch.status_code == 403


def test_student_rbac_and_hostel_isolation(test_client):
    client, _ = test_client
    token = make_test_jwt("u-student-1", "student1@messrescue.demo")
    headers = {"Authorization": f"Bearer {token}"}

    # Own hostel orders allowed
    own = client.get("/api/v1/rbac/student/orders?hostel_id=h-nilgiri", headers=headers)
    assert own.status_code == 200
    assert len(own.json()) == 1
    assert own.json()[0]["order_code"] == "MR-1001"

    # Other hostel denied
    other_hostel = client.get("/api/v1/rbac/student/orders?hostel_id=h-sahyadri", headers=headers)
    assert other_hostel.status_code == 403

    # Rep, Restaurant, Admin routes denied
    assert client.get("/api/v1/rbac/hostel-rep/members", headers=headers).status_code == 403
    assert client.get("/api/v1/rbac/restaurant/orders", headers=headers).status_code == 403
    assert client.get("/api/v1/rbac/admin/overview", headers=headers).status_code == 403


def test_hostel_rep_rbac_and_assigned_hostel_only(test_client):
    client, _ = test_client
    token = make_test_jwt("u-rep-nlg", "rep@messrescue.demo")
    headers = {"Authorization": f"Bearer {token}"}

    # Assigned hostel allowed
    own_members = client.get("/api/v1/rbac/hostel-rep/members?hostel_id=h-nilgiri", headers=headers)
    assert own_members.status_code == 200
    emails = [m["email"] for m in own_members.json()]
    assert "student1@messrescue.demo" in emails
    assert "student2@messrescue.demo" not in emails

    # Unassigned hostel denied
    other = client.get("/api/v1/rbac/hostel-rep/members?hostel_id=h-sahyadri", headers=headers)
    assert other.status_code == 403

    # Restaurant & Admin denied
    assert client.get("/api/v1/rbac/restaurant/orders", headers=headers).status_code == 403
    assert client.get("/api/v1/rbac/admin/overview", headers=headers).status_code == 403


def test_restaurant_partner_rbac_and_own_orders_only(test_client):
    client, _ = test_client
    token = make_test_jwt("u-partner-deccan", "partner@messrescue.demo")
    headers = {"Authorization": f"Bearer {token}"}

    # Own restaurant orders allowed
    own_orders = client.get("/api/v1/rbac/restaurant/orders?restaurant_id=r-deccan", headers=headers)
    assert own_orders.status_code == 200
    assert len(own_orders.json()) == 1
    assert own_orders.json()[0]["restaurant_id"] == "r-deccan"

    # Other restaurant denied
    other_rest = client.get("/api/v1/rbac/restaurant/orders?restaurant_id=r-wok", headers=headers)
    assert other_rest.status_code == 403

    # Restaurant list scoped to own restaurant
    rest_list = client.get("/api/v1/restaurants", headers=headers)
    assert rest_list.status_code == 200
    assert [r["id"] for r in rest_list.json()] == ["r-deccan"]

    # Rep & Admin denied
    assert client.get("/api/v1/rbac/hostel-rep/members", headers=headers).status_code == 403
    assert client.get("/api/v1/rbac/admin/overview", headers=headers).status_code == 403


def test_ops_admin_authorized_access_and_password_reset(test_client):
    client, mock_supa = test_client
    token = make_test_jwt("u-admin", "admin@messrescue.demo")
    headers = {"Authorization": f"Bearer {token}"}

    admin_res = client.get("/api/v1/rbac/admin/overview", headers=headers)
    assert admin_res.status_code == 200
    assert admin_res.json()["hostels_count"] == 2
    assert admin_res.json()["restaurants_count"] == 2

    # Admin can inspect any hostel or restaurant
    assert client.get("/api/v1/rbac/hostel-rep/members?hostel_id=h-sahyadri", headers=headers).status_code == 200
    assert client.get("/api/v1/rbac/restaurant/orders?restaurant_id=r-wok", headers=headers).status_code == 200

    # Password reset & token refresh
    reset_res = client.post("/api/v1/auth/password-reset", json={"email": "student1@messrescue.demo"})
    assert reset_res.status_code == 200
    assert "student1@messrescue.demo" in mock_supa.reset_requests

    refresh_res = client.post("/api/v1/auth/refresh", json={"refresh_token": "refresh-u-admin"})
    assert refresh_res.status_code == 200
    assert "access_token" in refresh_res.json()

    # Expired token rejected
    expired_token = make_test_jwt("u-admin", "admin@messrescue.demo", expired=True)
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code == 401
