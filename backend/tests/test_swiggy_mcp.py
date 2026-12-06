import asyncio
import os
from datetime import datetime, timedelta, timezone
import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.v1.endpoints.swiggy_mcp import get_swiggy_mcp_service
from app.core.config import Settings, get_settings
from app.db.session import Base, get_db
from app.main import app
from app.models.auth_models import Hostel, User, UserRoleAssignment
from app.services.swiggy_mcp_client import (
    MockSwiggyMcpAdapter,
    SwiggyMcpClient,
    SwiggyMcpError,
    SwiggyMcpService,
    read_tool_data,
)

TEST_JWT_SECRET = "test-supabase-jwt-secret-must-be-at-least-32-bytes"
TEST_DB_URL = "sqlite+aiosqlite:///./test_swiggy_mcp.db"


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
def mcp_client():
    if os.path.exists("./test_swiggy_mcp.db"):
        os.remove("./test_swiggy_mcp.db")

    engine = create_async_engine(TEST_DB_URL, future=True)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def init_db():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            db.add_all(
                [
                    Hostel(id="h-kitsw-a", name="KITSW Hostel A", code="KITSW-A", student_capacity=300, is_demo=True),
                    User(id="u-stu", email="stu@kitsw.edu", full_name="Aarav Student", active_role="student"),
                    UserRoleAssignment(user_id="u-stu", role="student", hostel_id="h-kitsw-a", is_primary=True),
                    User(id="u-rest", email="partner@kitsw.edu", full_name="Kitchen Partner", active_role="restaurant_partner"),
                    UserRoleAssignment(user_id="u-rest", role="restaurant_partner", restaurant_id="r-1", is_primary=True),
                ]
            )
            await db.commit()

    asyncio.run(init_db())

    async def override_get_db():
        async with SessionLocal() as session:
            yield session

    def override_get_settings():
        return Settings(
            SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
            DATABASE_URL=TEST_DB_URL,
            SWIGGY_MCP_MODE="mock",
            SWIGGY_MCP_OAUTH_TOKEN="",
        )

    mock_adapter = MockSwiggyMcpAdapter()
    service = SwiggyMcpService(mode="mock", mock_adapter=mock_adapter)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_get_settings
    app.dependency_overrides[get_swiggy_mcp_service] = lambda: service

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    asyncio.run(engine.dispose())
    if os.path.exists("./test_swiggy_mcp.db"):
        os.remove("./test_swiggy_mcp.db")


def test_read_tool_data_prefers_structured_content_and_handles_errors():
    payload = {
        "structuredContent": {"restaurants": [{"id": "r1", "name": "Biryani House"}]},
        "content": [{"type": "text", "text": "Found 1 restaurant"}],
    }
    assert read_tool_data(payload)["restaurants"][0]["id"] == "r1"

    # Fallback JSON envelope when structuredContent is omitted
    fallback = {
        "content": [{"type": "text", "text": '{"success": true, "data": {"bookingId": "bk-9"}}'}],
    }
    assert read_tool_data(fallback)["bookingId"] == "bk-9"

    # Error envelope detection
    err_payload = {
        "isError": True,
        "structuredContent": {"success": False, "error": {"message": "Restaurant closed", "reportId": "ERR-1"}},
    }
    with pytest.raises(SwiggyMcpError, match="Restaurant closed"):
        read_tool_data(err_payload)


def test_real_jsonrpc_client_session_reuse_sse_and_no_retry_on_order():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.content.decode("utf-8"))
        method = body["method"]
        tool_name = (body.get("params") or {}).get("name")
        calls.append((method, tool_name, request.headers.get("mcp-session-id"), request.headers.get("authorization")))

        if method == "initialize":
            return httpx.Response(
                200,
                headers={"Mcp-Session-Id": "sess-xyz-123", "Content-Type": "application/json"},
                json={"jsonrpc": "2.0", "id": body["id"], "result": {"protocolVersion": "2024-11-05"}},
            )
        if method == "tools/call":
            tool_name = body["params"]["name"]
            if tool_name == "search_restaurants":
                # Simulate Streamable HTTP SSE reply
                sse_body = (
                    'event: message\n'
                    'data: {"jsonrpc": "2.0", "id": 2, "result": {"structuredContent": {"restaurants": [{"id": "sw-1", "name": "Live House", "cuisines": ["Biryani"], "availabilityStatus": "OPEN"}], "dishes": [], "query": "biryani", "hasMore": false}}}\n\n'
                )
                return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text=sse_body)
            if tool_name == "place_food_order":
                return httpx.Response(503, text="Upstream timeout")
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": {}})

    transport = httpx.MockTransport(handler)
    client = SwiggyMcpClient("https://mcp.swiggy.com/food", "tok-live-abc", transport=transport)

    async def run_flow():
        res = await client.call_tool("search_restaurants", {"query": "biryani"})
        assert res["restaurants"][0]["name"] == "Live House"
        # Calling again must reuse Mcp-Session-Id without calling initialize a second time
        await client.call_tool("search_restaurants", {"query": "thali"})
        # Non-idempotent place_food_order must NEVER retry after 5xx
        with pytest.raises(SwiggyMcpError):
            await client.call_tool("place_food_order", {"addressId": "addr-1"})

    asyncio.run(run_flow())

    init_calls = [c for c in calls if c[0] == "initialize"]
    order_calls = [c for c in calls if c[1] == "place_food_order"]
    assert len(init_calls) == 1
    assert calls[1][2] == "sess-xyz-123"
    assert calls[1][3] == "Bearer tok-live-abc"
    assert len(order_calls) == 1
    # Total calls: 1 init + 2 searches + 1 failed place_food_order (zero retries!)
    assert len(calls) == 4


def test_real_client_rate_limit_429_and_rpc_32000():
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.content.decode("utf-8"))
        if body["method"] == "initialize":
            return httpx.Response(
                200,
                headers={"Mcp-Session-Id": "s-429"},
                json={"jsonrpc": "2.0", "id": body["id"], "result": {}},
            )
        attempts["n"] += 1
        if attempts["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0.01"}, text="Too Many Requests")
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": body["id"],
                "result": {"structuredContent": {"addresses": [{"id": "a1", "addressLine": "Gate A", "addressCategory": "Home"}]}},
            },
        )

    client = SwiggyMcpClient("https://mcp.swiggy.com/food", "tok", transport=httpx.MockTransport(handler))
    res = asyncio.run(client.call_tool("get_addresses", {}, max_attempts=2))
    assert res["addresses"][0]["id"] == "a1"
    assert attempts["n"] == 2


def test_fastapi_mcp_endpoints_mock_labels_cart_and_rbac(mcp_client):
    stu_headers = {"Authorization": f"Bearer {make_jwt('u-stu', 'stu@kitsw.edu')}"}
    partner_headers = {"Authorization": f"Bearer {make_jwt('u-rest', 'partner@kitsw.edu')}"}

    status_res = mcp_client.get("/api/mcp/status", headers=stu_headers)
    assert status_res.status_code == 200
    sdata = status_res.json()
    assert sdata["is_mock"] is True
    assert sdata["active_provider"] == "mock_swiggy_mcp_adapter"
    assert sdata["v1_cart_cap_inr"] == 1000.0

    tools_res = mcp_client.get("/api/mcp/tools?server=food", headers=stu_headers)
    assert tools_res.status_code == 200
    assert len(tools_res.json()["tools"]) == 20

    search_res = mcp_client.get("/api/mcp/restaurants?query=biryani", headers=stu_headers)
    assert search_res.status_code == 200
    sbody = search_res.json()
    assert sbody["is_mock"] is True
    assert sbody["restaurants"][0]["availabilityStatus"] == "OPEN"

    # Cart update + get_food_cart flow
    cart_res = mcp_client.post(
        "/api/mcp/cart",
        headers=stu_headers,
        json={
            "restaurantId": "swiggy-rest-biryani-house",
            "addressId": "mock-addr-kitsw-a",
            "cartItems": [{"menu_item_id": "hbh-chick-dum", "quantity": 2}],
        },
    )
    assert cart_res.status_code == 200
    cdata = cart_res.json()
    assert cdata["is_mock"] is True
    assert cdata["item_count"] == 2
    assert cdata["pricing"]["item_total"] == 350.0

    # Place order rejects if userConfirmed is False
    unconfirmed = mcp_client.post(
        "/api/mcp/order",
        headers=stu_headers,
        json={"addressId": "mock-addr-kitsw-a", "paymentMethod": "Cash", "userConfirmed": False},
    )
    assert unconfirmed.status_code == 400

    # Confirmed mock order succeeds clearly labeled simulated
    confirmed = mcp_client.post(
        "/api/mcp/order",
        headers=stu_headers,
        json={"addressId": "mock-addr-kitsw-a", "paymentMethod": "Cash", "userConfirmed": True},
    )
    assert confirmed.status_code == 200
    odata = confirmed.json()
    assert odata["is_mock"] is True
    assert odata["status"] == "SIMULATED_CONFIRMED"
    assert "SIMULATED ORDER ONLY" in odata["warning"]

    # Restaurant partner cannot place student Food MCP orders
    partner_blocked = mcp_client.post(
        "/api/mcp/order",
        headers=partner_headers,
        json={"addressId": "mock-addr-kitsw-a", "paymentMethod": "Cash", "userConfirmed": True},
    )
    assert partner_blocked.status_code == 403
