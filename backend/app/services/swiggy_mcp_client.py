from __future__ import annotations

import asyncio
import json
import random
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional

import httpx

from app.schemas.mcp_schemas import (
    McpAddressItem,
    McpAddressesResponse,
    McpCartLineItem,
    McpCartOffers,
    McpCartPricing,
    McpCartResponse,
    McpCartUpdateRequest,
    McpIntegrationStatusResponse,
    McpMenuCategory,
    McpMenuItemSummary,
    McpMenuSearchResponse,
    McpMode,
    McpPlaceOrderRequest,
    McpPlaceOrderResponse,
    McpRestaurantMenuResponse,
    McpRestaurantSearchResponse,
    McpRestaurantSummary,
    McpToolDefinition,
    McpToolsListResponse,
)


class SwiggyMcpError(RuntimeError):
    """Typed error mapped from Swiggy MCP HTTP status, JSON-RPC code, or tool envelope."""

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        rpc_code: Optional[int] = None,
        retry_after_seconds: Optional[float] = None,
        report_id: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.rpc_code = rpc_code
        self.retry_after_seconds = retry_after_seconds
        self.report_id = report_id

    @property
    def is_auth_error(self) -> bool:
        return self.status_code == 401 or self.rpc_code == -32001

    @property
    def is_rate_limited(self) -> bool:
        return self.status_code == 429 or self.rpc_code == -32000

    @property
    def is_retryable(self) -> bool:
        if self.is_auth_error or self.status_code == 400 or self.rpc_code == -32003:
            return False
        if self.is_rate_limited:
            return True
        if self.status_code is None:
            return True
        return (500 <= self.status_code < 600) or self.rpc_code == -32603


def read_tool_data(result: Dict[str, Any]) -> Dict[str, Any]:
    """Extract structured payload per Swiggy's read-tool-results specification.

    Prefers `structuredContent`, checks `isError` and `"success": false` error envelopes,
    and falls back to JSON-encoded envelope inside `content[0].text`.
    """
    structured = result.get("structuredContent")
    content_blocks = result.get("content") or []
    text = next(
        (b.get("text") for b in content_blocks if isinstance(b, dict) and b.get("type") == "text"),
        None,
    )

    envelope: Optional[Dict[str, Any]] = None
    if isinstance(text, str):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                envelope = parsed
        except json.JSONDecodeError:
            pass

    def _failed(payload: Any) -> bool:
        return isinstance(payload, dict) and payload.get("success") is False and payload.get("error") is not None

    if result.get("isError") or _failed(structured) or _failed(envelope):
        err = (structured or {}).get("error") if _failed(structured) else None
        if err is None and _failed(envelope):
            err = envelope.get("error")
        if isinstance(err, dict):
            msg = err.get("message") or text or "Swiggy MCP tool call failed"
            raise SwiggyMcpError(msg, report_id=err.get("reportId"))
        raise SwiggyMcpError(str(err or text or "Swiggy MCP tool call failed"))

    if isinstance(structured, dict) and len(structured) > 0:
        return structured

    if isinstance(envelope, dict):
        siblings = {k: v for k, v in envelope.items() if k not in {"success", "message", "data"}}
        data = envelope.get("data")
        if data is None:
            return siblings
        if isinstance(data, dict):
            return {**siblings, **data}
        return {"data": data, **siblings}

    raise SwiggyMcpError("Tool result returned no machine-readable structuredContent or JSON envelope.")


# Documented official tool catalog (verified from https://mcp.swiggy.com/builders/llms.txt)
OFFICIAL_FOOD_TOOLS: List[McpToolDefinition] = [
    McpToolDefinition(
        name="get_addresses",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Discover",
        behaviour="read-only",
        description="Fetch paginated saved delivery addresses (10 per page) plus defaultAddressId resolution.",
        optional_params=["page", "pageSize", "explicitAddressId", "selectedAddressId", "latitude", "longitude"],
        output_fields=["addresses[].id", "addressLine", "addressCategory", "pagination", "resolution.defaultAddressId"],
    ),
    McpToolDefinition(
        name="create_address",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Discover",
        behaviour="mutating",
        description="Create a new saved delivery address (geocodes coordinates if omitted).",
        required_params=["fullAddress", "addressLine", "addressLine2", "city", "postalCode", "userName", "userPhone"],
        optional_params=["locality", "latitude", "longitude", "addressCategory", "addressTag", "receiverName", "receiverPhone"],
        output_fields=["addressId", "addressLine", "addressCategory"],
    ),
    McpToolDefinition(
        name="delete_address",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Discover",
        behaviour="mutating",
        description="Delete a saved delivery address for the authenticated user.",
        required_params=["addressId"],
        output_fields=["deletedAddressId"],
    ),
    McpToolDefinition(
        name="search_restaurants",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Discover",
        behaviour="read-only",
        description="Search Swiggy Food delivery restaurants and dishes near addressId or lat/lng.",
        required_params=["query"],
        optional_params=["addressId", "latitude", "longitude", "offset"],
        output_fields=["restaurants[]", "dishes[]", "nextOffset", "totalRestaurants", "hasMore"],
        limitations="Requires addressId or lat/lng; returns availabilityStatus OPEN/CLOSED/UNAVAILABLE.",
    ),
    McpToolDefinition(
        name="get_restaurant_menu",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Discover",
        behaviour="read-only",
        description="Browse a restaurant's menu paginated by categories (max 8 categories/page, <=10 items/category).",
        required_params=["restaurantId"],
        optional_params=["addressId", "latitude", "longitude", "page", "pageSize"],
        output_fields=["restaurant", "categories[]", "totalCategories", "page", "pageSize", "hasMore"],
    ),
    McpToolDefinition(
        name="search_menu",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Discover",
        behaviour="read-only",
        description="Search dishes with full variants/variantsV2/addons details (optional restaurant scope).",
        required_params=["query"],
        optional_params=["addressId", "latitude", "longitude", "restaurantIdOfAddedItem", "vegFilter", "offset"],
        output_fields=["items[]", "totalItems", "hasMore", "nextOffset"],
        limitations="vegFilter only supports 1 (veg-only) or 0 (mixed); no non-veg-only filter.",
    ),
    McpToolDefinition(
        name="update_food_cart",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Cart",
        behaviour="mutating",
        description="Add/update items in single-user single-restaurant Food cart; auto-flushes on restaurant change.",
        required_params=["restaurantId", "cartItems"],
        optional_params=["addressId", "latitude", "longitude", "restaurantName", "cutleryOptIn"],
        output_fields=["data.cart_id", "data.items[]", "data.pricing", "data.offers"],
        limitations="Single-user OAuth cart only; switching restaurantId flushes prior items.",
    ),
    McpToolDefinition(
        name="get_food_cart",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Cart",
        behaviour="read-only",
        description="Retrieve live Swiggy Food cart pricing breakdown (item_total, delivery_charge, taxes_and_charges, to_pay).",
        required_params=["addressId"],
        optional_params=["restaurantName"],
        output_fields=["data.cart_id", "data.restaurant", "data.items[]", "data.pricing", "data.offers"],
    ),
    McpToolDefinition(
        name="flush_food_cart",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Cart",
        behaviour="mutating",
        description="Clear all items in the authenticated user's Swiggy Food cart.",
        output_fields=["statusCode", "statusMessage"],
    ),
    McpToolDefinition(
        name="fetch_food_coupons",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Cart",
        behaviour="read-only",
        description="List COD-valid food delivery coupons and offers.",
        required_params=["restaurantId", "addressId"],
        optional_params=["couponCode"],
        output_fields=["coupon_sections[]"],
    ),
    McpToolDefinition(
        name="apply_food_coupon",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Cart",
        behaviour="mutating",
        description="Apply couponCode to the active Food cart.",
        required_params=["couponCode", "addressId"],
        optional_params=["cartId"],
        output_fields=["data.pricing", "data.offers.coupon_applied", "data.offers.coupon_discount"],
    ),
    McpToolDefinition(
        name="get_payment_options",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Payment",
        behaviour="read-only",
        description="Fetch payment options supported for the active checkout (Cash/COD, UPI intent/QR, SwiggyPay).",
        optional_params=["addressId"],
        output_fields=["paymentMethods[]"],
    ),
    McpToolDefinition(
        name="place_food_order",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Order",
        behaviour="mutating",
        description="Place a live Swiggy Food order (NON-IDEMPOTENT; hard INR 1000 v1 cap).",
        required_params=["addressId"],
        optional_params=["paymentMethod", "intentApp", "generateUPIQR", "noteToRestaurant"],
        output_fields=["orderId", "status", "normalizedStatus", "totalAmount", "paasId", "upiIntentUrl"],
        limitations="Requires explicit user confirmation, max INR 1000 v1 cart cap, NOT idempotent; cancel unsupported via MCP.",
    ),
    McpToolDefinition(
        name="check_payment_status",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Payment",
        behaviour="read-only",
        description="Poll UPI transaction status during payment confirmation.",
        required_params=["paasId"],
        optional_params=["orderId", "addressId", "cartId", "lat", "lng"],
        output_fields=["paymentStatus", "isTerminal", "message"],
    ),
    McpToolDefinition(
        name="confirm_order",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Payment",
        behaviour="mutating",
        description="Finalize UPI order after payment status succeeds.",
        required_params=["orderId", "addressId", "lat", "lng"],
        optional_params=["transactionId", "paasId", "cartId"],
        output_fields=["orderId", "status", "normalizedStatus"],
    ),
    McpToolDefinition(
        name="get_food_orders",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Track",
        behaviour="read-only",
        description="List recent or active Food orders (recommended recovery check if place_food_order times out).",
        required_params=["addressId"],
        optional_params=["activeOnly", "orderCount"],
        output_fields=["orders[]"],
    ),
    McpToolDefinition(
        name="get_food_order_details",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Track",
        behaviour="read-only",
        description="Fetch itemized bill and status for a specific orderId.",
        required_params=["orderId"],
        output_fields=["orderId", "items[]", "totalAmount", "orderStatus"],
    ),
    McpToolDefinition(
        name="track_food_order",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Track",
        behaviour="read-only",
        description="Track live ETA and delivery status (poll >=10s apart).",
        optional_params=["orderId"],
        output_fields=["orders[].orderStatus", "orders[].etaText"],
    ),
    McpToolDefinition(
        name="get_food_delivery_status",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Track",
        behaviour="read-only",
        description="Fetch delivery partner milestone status for orderId.",
        required_params=["orderId"],
        output_fields=["orderId", "deliveryStatus", "eta"],
    ),
    McpToolDefinition(
        name="report_error",
        server="food",
        endpoint="https://mcp.swiggy.com/food",
        stage="Support",
        behaviour="mutating",
        description="Generate a pre-filled Swiggy Builders diagnostic report (mailto + summary).",
        required_params=["tool", "errorMessage"],
        optional_params=["domain", "flowDescription", "toolContext", "userNotes"],
        output_fields=["mailtoLink", "summary"],
    ),
]

OFFICIAL_DINEOUT_TOOLS: List[McpToolDefinition] = [
    McpToolDefinition(
        name="search_restaurants_dineout",
        server="dineout",
        endpoint="https://mcp.swiggy.com/dineout",
        stage="Find",
        behaviour="read-only",
        description="Find dine-in restaurants for table reservations and group outings.",
        required_params=["query", "latitude", "longitude"],
        optional_params=["entityType", "limit", "filters", "sortKey", "offset"],
        output_fields=["restaurants[]", "availableFilters[]", "availableSorts[]"],
    ),
    McpToolDefinition(
        name="get_restaurant_details",
        server="dineout",
        endpoint="https://mcp.swiggy.com/dineout",
        stage="Find",
        behaviour="read-only",
        description="Fetch dine-in restaurant details, offers, and highlights.",
        required_params=["restaurantId", "latitude", "longitude"],
        output_fields=["restaurant", "offers[]"],
    ),
    McpToolDefinition(
        name="get_available_slots",
        server="dineout",
        endpoint="https://mcp.swiggy.com/dineout",
        stage="Book",
        behaviour="read-only",
        description="Check table reservation time slots and party size availability.",
        required_params=["restaurantId", "guestCount", "date"],
        optional_params=["latitude", "longitude"],
        output_fields=["slots[]"],
    ),
    McpToolDefinition(
        name="book_table",
        server="dineout",
        endpoint="https://mcp.swiggy.com/dineout",
        stage="Book",
        behaviour="mutating",
        description="Confirm a table reservation (NON-IDEMPOTENT).",
        required_params=["restaurantId", "slotId", "guestCount"],
        output_fields=["bookingId", "status"],
    ),
]


class SwiggyMcpClient:
    """Standard Streamable HTTP JSON-RPC 2.0 client for Swiggy MCP servers.

    Implements Swiggy Builders Club guidance:
    - Single `initialize` handshake reused via `Mcp-Session-Id` header
    - `Authorization: Bearer <user_oauth_token>` from OAuth 2.1 + PKCE
    - `Accept: application/json, text/event-stream` handling both JSON and SSE envelopes
    - Exponential backoff with jitter on read-only tools + `Retry-After` honoring on HTTP 429
    - Never auto-retries `place_food_order` / `book_table` (non-idempotent write guard)
    """

    NON_IDEMPOTENT_TOOLS = frozenset({"place_food_order", "checkout", "book_table", "place_event_order"})

    def __init__(
        self,
        endpoint_url: str,
        oauth_token: str,
        *,
        timeout_seconds: float = 20.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.endpoint_url = endpoint_url.rstrip("/")
        self.oauth_token = oauth_token
        self.timeout_seconds = timeout_seconds
        self._transport = transport
        self._session_id: Optional[str] = None
        self._rpc_counter = 0

    def _next_id(self) -> int:
        self._rpc_counter += 1
        return self._rpc_counter

    def _headers(self) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.oauth_token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        return headers

    @staticmethod
    def _parse_rpc_payload(response: httpx.Response) -> Dict[str, Any]:
        content_type = (response.headers.get("content-type") or "").lower()
        body_text = response.text or ""
        if "text/event-stream" in content_type or body_text.lstrip().startswith("data:") or "event:" in body_text[:80]:
            last_json: Optional[Dict[str, Any]] = None
            for line in body_text.splitlines():
                stripped = line.strip()
                if stripped.startswith("data:"):
                    raw = stripped[5:].strip()
                    if raw and raw != "[DONE]":
                        try:
                            last_json = json.loads(raw)
                        except json.JSONDecodeError:
                            continue
            if last_json is not None:
                return last_json
            raise SwiggyMcpError("Empty or malformed SSE response from Swiggy MCP server", status_code=response.status_code)
        try:
            return response.json()
        except Exception as exc:
            raise SwiggyMcpError(
                f"Non-JSON response ({response.status_code}): {body_text[:200]}",
                status_code=response.status_code,
            ) from exc

    async def _post_rpc(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": method,
        }
        if params is not None:
            payload["params"] = params

        client_kwargs: Dict[str, Any] = {"timeout": self.timeout_seconds}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        async with httpx.AsyncClient(**client_kwargs) as client:
            resp = await client.post(self.endpoint_url, headers=self._headers(), json=payload)

        session_hdr = resp.headers.get("mcp-session-id") or resp.headers.get("Mcp-Session-Id")
        if session_hdr:
            self._session_id = session_hdr

        retry_after: Optional[float] = None
        if resp.headers.get("Retry-After"):
            try:
                retry_after = float(resp.headers["Retry-After"])
            except ValueError:
                retry_after = None

        if resp.status_code == 401:
            raise SwiggyMcpError("Swiggy OAuth token missing or expired (HTTP 401)", status_code=401)
        if resp.status_code == 429:
            raise SwiggyMcpError(
                "Swiggy MCP rate limit exceeded (HTTP 429)",
                status_code=429,
                retry_after_seconds=retry_after or 2.0,
            )
        if resp.status_code >= 400:
            raise SwiggyMcpError(
                f"Swiggy MCP HTTP {resp.status_code}: {resp.text[:200]}",
                status_code=resp.status_code,
            )

        data = self._parse_rpc_payload(resp)
        if "error" in data and isinstance(data["error"], dict):
            err = data["error"]
            rpc_code = err.get("code")
            raise SwiggyMcpError(
                err.get("message") or "JSON-RPC error from Swiggy MCP",
                status_code=resp.status_code,
                rpc_code=rpc_code,
                retry_after_seconds=retry_after if rpc_code == -32000 else None,
            )
        return data.get("result", data)

    async def ensure_initialized(self) -> None:
        if self._session_id:
            return
        await self._post_rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "mess-rescue-fastapi", "version": "1.0.0"},
            },
        )

    async def list_tools(self) -> List[Dict[str, Any]]:
        await self.ensure_initialized()
        result = await self._post_rpc("tools/list", {})
        tools = result.get("tools") or []
        return tools if isinstance(tools, list) else []

    async def call_tool(
        self,
        name: str,
        arguments: Optional[Dict[str, Any]] = None,
        *,
        max_attempts: int = 3,
    ) -> Dict[str, Any]:
        await self.ensure_initialized()

        # Critical Swiggy safety rule: NEVER automatically retry non-idempotent placement calls.
        attempts_allowed = 1 if name in self.NON_IDEMPOTENT_TOOLS else max_attempts
        attempt = 0
        while True:
            try:
                raw_result = await self._post_rpc(
                    "tools/call",
                    {"name": name, "arguments": arguments or {}},
                )
                return read_tool_data(raw_result)
            except httpx.TimeoutException as exc:
                attempt += 1
                if attempt >= attempts_allowed:
                    raise SwiggyMcpError(
                        f"Timeout calling Swiggy MCP `{name}`; verify get_food_orders before retrying if mutating."
                    ) from exc
                await asyncio.sleep(0.5 * (2 ** (attempt - 1)))
            except SwiggyMcpError as exc:
                attempt += 1
                if attempt >= attempts_allowed or not exc.is_retryable:
                    raise
                delay = exc.retry_after_seconds or (0.5 * (2 ** (attempt - 1)) + random.uniform(0, 0.2))
                await asyncio.sleep(min(delay, 5.0))


@dataclass
class MockUserCartState:
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None
    address_id: str = "mock-addr-kitsw-a"
    cutlery_opt_in: bool = False
    items: List[Dict[str, Any]] = field(default_factory=list)


class MockSwiggyMcpAdapter:
    """Clearly labeled simulated Swiggy MCP adapter for local development without OAuth credentials.

    Exposes ONLY capabilities present on Swiggy's official `/food` MCP tool contract
    (addresses, discovery, menu browse/search, single-restaurant cart, and COD/UPI order simulation).
    Does NOT perform custom Mess Rescue hostel pooling, split fees, or skip-risk ML.
    """

    PROVIDER = "mock_swiggy_mcp_adapter"

    MOCK_ADDRESSES = [
        {
            "id": "mock-addr-kitsw-a",
            "addressLine": "Hostel Block A Main Gate, KITSW Campus, Warangal 506015",
            "addressCategory": "Hostel",
            "latitude": 18.0056,
            "longitude": 79.5542,
        },
        {
            "id": "mock-addr-nlg-gate",
            "addressLine": "Nilgiri Hostel Drop Point, Main Road, Hyderabad 500032",
            "addressCategory": "Other",
            "latitude": 17.4455,
            "longitude": 78.3489,
        },
    ]

    MOCK_RESTAURANTS = [
        {
            "id": "swiggy-rest-biryani-house",
            "name": "Hyderabad Biryani House",
            "cuisines": ["Biryani", "Mughlai", "South Indian"],
            "avgRating": 4.4,
            "totalRatings": "5K+",
            "costForTwo": "INR 350 for two",
            "areaName": "Hanamkonda Main",
            "distanceKm": 2.4,
            "deliveryTimeMinutes": 28,
            "deliveryTimeRange": "25-30 mins",
            "veg": False,
            "offer": "20% OFF up to INR 60",
            "availabilityStatus": "OPEN",
        },
        {
            "id": "swiggy-rest-dilli-tandoor",
            "name": "Dilli Tandoor & Thali Co.",
            "cuisines": ["North Indian", "Thalis", "Tandoor"],
            "avgRating": 4.3,
            "totalRatings": "2.8K+",
            "costForTwo": "INR 260 for two",
            "areaName": "Kazipet Circle",
            "distanceKm": 1.9,
            "deliveryTimeMinutes": 24,
            "deliveryTimeRange": "20-25 mins",
            "veg": True,
            "offer": "Flat INR 40 OFF above INR 199",
            "availabilityStatus": "OPEN",
        },
        {
            "id": "swiggy-rest-bowlcraft",
            "name": "BowlCraft Macro Kitchen",
            "cuisines": ["Healthy Food", "Bowls", "High Protein"],
            "avgRating": 4.5,
            "totalRatings": "1.2K+",
            "costForTwo": "INR 320 for two",
            "areaName": "Subedari",
            "distanceKm": 3.1,
            "deliveryTimeMinutes": 32,
            "deliveryTimeRange": "30-35 mins",
            "veg": False,
            "offer": "Free protein boost add-on",
            "availabilityStatus": "OPEN",
        },
    ]

    MOCK_MENUS: Dict[str, List[Dict[str, Any]]] = {
        "swiggy-rest-biryani-house": [
            {
                "title": "Signature Biryanis",
                "categoryId": "cat-biryani",
                "items": [
                    {
                        "id": "hbh-chick-dum",
                        "menu_item_id": "hbh-chick-dum",
                        "name": "Hyderabadi Chicken Dum Biryani",
                        "price": 175.0,
                        "isVeg": False,
                        "inStock": 1,
                        "isBestseller": True,
                        "hasVariants": True,
                        "hasAddons": True,
                        "description": "Long-grain basmati layered with spiced chicken, served with mirchi ka salan.",
                    },
                    {
                        "id": "hbh-paneer-dum",
                        "menu_item_id": "hbh-paneer-dum",
                        "name": "Paneer 65 Biryani Bowl",
                        "price": 155.0,
                        "isVeg": True,
                        "inStock": 1,
                        "isBestseller": True,
                        "hasVariants": False,
                        "hasAddons": True,
                        "description": "Aromatic dum rice topped with crispy spiced paneer cubes.",
                    },
                ],
            },
            {
                "title": "Curries & Breads",
                "categoryId": "cat-curries",
                "items": [
                    {
                        "id": "hbh-mirchi-salan",
                        "menu_item_id": "hbh-mirchi-salan",
                        "name": "Veg Pulao + Raita Combo",
                        "price": 105.0,
                        "isVeg": True,
                        "inStock": 1,
                        "isBestseller": False,
                        "description": "Mild fragrant vegetable pulao with cooling cucumber raita.",
                    }
                ],
            },
        ],
        "swiggy-rest-dilli-tandoor": [
            {
                "title": "Homestyle Meals & Bowls",
                "categoryId": "cat-meals",
                "items": [
                    {
                        "id": "dt-veg-meals",
                        "menu_item_id": "dt-veg-meals",
                        "name": "Student Veg Thali",
                        "price": 90.0,
                        "isVeg": True,
                        "inStock": 1,
                        "isBestseller": True,
                        "description": "Yellow dal tadka, seasonal sabzi, 3 rotis, steamed rice, and curd.",
                    },
                    {
                        "id": "dt-paneer-rice",
                        "menu_item_id": "dt-paneer-rice",
                        "name": "Mild Paneer Butter Rice Bowl",
                        "price": 105.0,
                        "isVeg": True,
                        "inStock": 1,
                        "isBestseller": False,
                        "description": "Creamy lightly-spiced paneer makhani over jeera rice.",
                    },
                    {
                        "id": "dt-curd-rice",
                        "menu_item_id": "dt-curd-rice",
                        "name": "Tempered Curd Rice",
                        "price": 70.0,
                        "isVeg": True,
                        "inStock": 1,
                        "isBestseller": False,
                        "description": "Soothing south-north fusion yogurt rice, zero chilli heat.",
                    },
                ],
            }
        ],
        "swiggy-rest-bowlcraft": [
            {
                "title": "High-Protein Bowls",
                "categoryId": "cat-protein",
                "items": [
                    {
                        "id": "bc-grilled-chicken",
                        "menu_item_id": "bc-grilled-chicken",
                        "name": "Peri-Herb Grilled Chicken Rice Bowl (42g Protein)",
                        "price": 185.0,
                        "isVeg": False,
                        "inStock": 1,
                        "isBestseller": True,
                        "description": "160g herb grilled chicken breast with brown rice and sautéed veggies.",
                    },
                    {
                        "id": "bc-paneer-quinoa",
                        "menu_item_id": "bc-paneer-quinoa",
                        "name": "Charred Paneer Quinoa Power Bowl (32g Protein)",
                        "price": 165.0,
                        "isVeg": True,
                        "inStock": 1,
                        "isBestseller": True,
                        "description": "Cottage cheese cubes, chickpeas, quinoa, and tahini drizzle.",
                    },
                ],
            }
        ],
    }

    def __init__(self) -> None:
        self._user_carts: Dict[str, MockUserCartState] = {}
        self._mock_orders: Dict[str, Dict[str, Any]] = {}

    def _find_item(self, item_id: str, restaurant_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        rest_ids = [restaurant_id] if restaurant_id and restaurant_id in self.MOCK_MENUS else list(self.MOCK_MENUS.keys())
        for rid in rest_ids:
            rest = next((r for r in self.MOCK_RESTAURANTS if r["id"] == rid), {})
            for cat in self.MOCK_MENUS[rid]:
                for item in cat["items"]:
                    if item["menu_item_id"] == item_id or item["id"] == item_id:
                        return {**item, "restaurant_id": rid, "restaurant_name": rest.get("name"), "category": cat["title"]}
        return None

    def get_addresses(self) -> Dict[str, Any]:
        return {
            "addresses": self.MOCK_ADDRESSES,
            "resolution": {"defaultAddressId": self.MOCK_ADDRESSES[0]["id"]},
        }

    def search_restaurants(self, query: str) -> Dict[str, Any]:
        q = query.strip().lower()
        matched_restaurants: List[Dict[str, Any]] = []
        matched_dishes: List[Dict[str, Any]] = []

        for r in self.MOCK_RESTAURANTS:
            menu_cats = self.MOCK_MENUS.get(r["id"], [])
            rest_hit = (
                not q
                or q in r["name"].lower()
                or any(q in c.lower() for c in r["cuisines"])
                or any(q in item["name"].lower() for cat in menu_cats for item in cat["items"])
            )
            if rest_hit:
                matched_restaurants.append(r)
            for cat in menu_cats:
                for item in cat["items"]:
                    if not q or q in item["name"].lower() or q in r["name"].lower() or q in (item.get("description") or "").lower():
                        matched_dishes.append(
                            {
                                "id": item["id"],
                                "menu_item_id": item["menu_item_id"],
                                "name": item["name"],
                                "price": item["price"],
                                "isVeg": item["isVeg"],
                                "description": item.get("description"),
                                "category": cat["title"],
                                "inStock": item["inStock"],
                                "restaurant_id": r["id"],
                                "restaurant_name": r["name"],
                                "rating": r["avgRating"],
                            }
                        )

        return {
            "query": query,
            "restaurants": matched_restaurants,
            "dishes": matched_dishes,
            "totalRestaurants": len(matched_restaurants),
            "hasMore": False,
        }

    def get_restaurant_menu(self, restaurant_id: str, page: int = 1, page_size: int = 5) -> Dict[str, Any]:
        rest = next((r for r in self.MOCK_RESTAURANTS if r["id"] == restaurant_id), None)
        if rest is None:
            raise SwiggyMcpError(f"Unknown mock Swiggy restaurantId '{restaurant_id}'", status_code=404)
        cats = self.MOCK_MENUS.get(restaurant_id, [])
        start = max(0, (page - 1) * page_size)
        sliced = cats[start : start + page_size]
        return {
            "restaurant": {
                "id": rest["id"],
                "name": rest["name"],
                "cuisines": rest["cuisines"],
                "avgRating": rest["avgRating"],
                "isOpen": rest["availabilityStatus"] == "OPEN",
                "deliveryTime": rest["deliveryTimeMinutes"],
                "slaString": rest["deliveryTimeRange"],
            },
            "categories": [
                {
                    "title": c["title"],
                    "categoryId": c["categoryId"],
                    "totalItems": len(c["items"]),
                    "hasMoreItems": False,
                    "items": c["items"],
                }
                for c in sliced
            ],
            "totalCategories": len(cats),
            "page": page,
            "pageSize": page_size,
            "hasMore": start + page_size < len(cats),
        }

    def search_menu(
        self,
        query: str,
        restaurant_id: Optional[str] = None,
        veg_filter: Optional[int] = None,
    ) -> Dict[str, Any]:
        q = query.strip().lower()
        matches: List[Dict[str, Any]] = []
        rids = [restaurant_id] if restaurant_id and restaurant_id in self.MOCK_MENUS else list(self.MOCK_MENUS.keys())
        for rid in rids:
            rest = next((r for r in self.MOCK_RESTAURANTS if r["id"] == rid), {})
            for cat in self.MOCK_MENUS[rid]:
                for item in cat["items"]:
                    if veg_filter == 1 and not item.get("isVeg"):
                        continue
                    if not q or q in item["name"].lower() or q in (item.get("description") or "").lower() or q in cat["title"].lower():
                        matches.append(
                            {
                                "menu_item_id": item["menu_item_id"],
                                "id": item["id"],
                                "name": item["name"],
                                "price": item["price"],
                                "isVeg": item["isVeg"],
                                "inStock": item["inStock"],
                                "restaurant_id": rid,
                                "restaurant_name": rest.get("name"),
                                "hasVariants": item.get("hasVariants", False),
                                "hasAddons": item.get("hasAddons", False),
                                "isBestseller": item.get("isBestseller", False),
                                "category": cat["title"],
                                "description": item.get("description"),
                            }
                        )
        return {
            "query": query,
            "restaurantIdOfAddedItem": restaurant_id,
            "items": matches,
            "totalItems": len(matches),
            "hasMore": False,
        }

    def update_food_cart(self, user_id: str, payload: McpCartUpdateRequest) -> Dict[str, Any]:
        state = self._user_carts.setdefault(user_id, MockUserCartState())
        # Enforce single-restaurant cart flush rule documented in order-food.md
        if state.restaurant_id != payload.restaurantId:
            state.items = []
        rest = next((r for r in self.MOCK_RESTAURANTS if r["id"] == payload.restaurantId), None)
        state.restaurant_id = payload.restaurantId
        state.restaurant_name = payload.restaurantName or (rest["name"] if rest else payload.restaurantId)
        if payload.addressId:
            state.address_id = payload.addressId
        if payload.cutleryOptIn is not None:
            state.cutlery_opt_in = payload.cutleryOptIn

        resolved_items: List[Dict[str, Any]] = []
        for entry in payload.cartItems:
            found = self._find_item(entry.menu_item_id, payload.restaurantId)
            if not found:
                raise SwiggyMcpError(
                    f"Menu item '{entry.menu_item_id}' not found on restaurant '{payload.restaurantId}'",
                    status_code=400,
                )
            unit_price = float(found["price"])
            line_total = round(unit_price * entry.quantity, 2)
            resolved_items.append(
                {
                    "menu_item_id": entry.menu_item_id,
                    "name": found["name"],
                    "quantity": entry.quantity,
                    "is_veg": found["isVeg"],
                    "subtotal": line_total,
                    "total": line_total,
                    "final_price": line_total,
                    "in_stock": bool(found["inStock"]),
                }
            )
        state.items = resolved_items
        return self.get_food_cart(user_id, state.address_id)

    def get_food_cart(self, user_id: str, address_id: Optional[str] = None) -> Dict[str, Any]:
        state = self._user_carts.get(user_id)
        if not state or not state.items:
            return {
                "data": {
                    "cart_id": f"mock-cart-{user_id[:8]}",
                    "restaurant": None,
                    "items": [],
                    "item_count": 0,
                    "pricing": {
                        "item_total": 0.0,
                        "delivery_charge": 0.0,
                        "taxes_and_charges": 0.0,
                        "to_pay": 0.0,
                    },
                    "offers": {"coupon_applied": None, "coupon_discount": 0.0, "free_delivery_applied": False},
                }
            }
        item_total = round(sum(i["total"] for i in state.items), 2)
        solo_delivery = 38.0
        taxes = round(item_total * 0.05, 2)
        to_pay = round(item_total + solo_delivery + taxes, 2)
        return {
            "data": {
                "cart_id": f"mock-cart-{user_id[:8]}",
                "restaurant": {"id": state.restaurant_id, "name": state.restaurant_name},
                "items": state.items,
                "item_count": sum(i["quantity"] for i in state.items),
                "pricing": {
                    "item_total": item_total,
                    "delivery_charge": solo_delivery,
                    "delivery_charge_strikeoff": 45.0,
                    "taxes_and_charges": taxes,
                    "to_pay": to_pay,
                },
                "offers": {"coupon_applied": None, "coupon_discount": 0.0, "free_delivery_applied": False},
            }
        }

    def flush_food_cart(self, user_id: str) -> Dict[str, Any]:
        self._user_carts.pop(user_id, None)
        return {"statusCode": 0, "statusMessage": "Mock Swiggy Food cart cleared"}

    def place_food_order(self, user_id: str, req: McpPlaceOrderRequest) -> Dict[str, Any]:
        if not req.userConfirmed:
            raise SwiggyMcpError(
                "Explicit user confirmation (userConfirmed=true) is required before calling place_food_order.",
                status_code=400,
            )
        cart = self.get_food_cart(user_id, req.addressId)["data"]
        if not cart["items"]:
            raise SwiggyMcpError("Cannot place order with empty cart.", status_code=400)
        to_pay = float(cart["pricing"]["to_pay"])
        if to_pay > 1000.0:
            raise SwiggyMcpError(
                f"Cart total INR {to_pay} exceeds Swiggy Builders Club v1 INR 1000 cap.",
                status_code=400,
            )
        order_id = f"MOCK-SWG-{uuid.uuid4().hex[:8].upper()}"
        addr = next((a["addressLine"] for a in self.MOCK_ADDRESSES if a["id"] == req.addressId), req.addressId)
        status_val = "PENDING_PAYMENT" if req.paymentMethod == "UPI" else "SIMULATED_CONFIRMED"
        norm_val = "pending" if req.paymentMethod == "UPI" else "success"
        record = {
            "orderId": order_id,
            "status": status_val,
            "normalizedStatus": norm_val,
            "restaurantName": (cart["restaurant"] or {}).get("name"),
            "totalAmount": to_pay,
            "estimatedDelivery": "28 mins (simulated)",
            "deliveryAddress": addr,
            "paymentMethod": req.paymentMethod,
            "items": cart["items"],
        }
        self._mock_orders[order_id] = record
        if norm_val == "success":
            self._user_carts.pop(user_id, None)
        return record


_SHARED_MOCK_ADAPTER = MockSwiggyMcpAdapter()


class SwiggyMcpService:
    """Service layer enforcing separation between Swiggy MCP calls and Mess Rescue custom logic."""

    def __init__(
        self,
        *,
        mode: McpMode = "auto",
        food_url: str = "https://mcp.swiggy.com/food",
        dineout_url: str = "https://mcp.swiggy.com/dineout",
        oauth_token: Optional[str] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
        mock_adapter: Optional[MockSwiggyMcpAdapter] = None,
    ) -> None:
        self.mode: McpMode = mode
        self.food_url = food_url
        self.dineout_url = dineout_url
        self.oauth_token = oauth_token or ""
        self._transport = transport
        self._mock = mock_adapter or _SHARED_MOCK_ADAPTER

    def _use_live(self, request_token: Optional[str] = None) -> Optional[str]:
        effective_token = (request_token or self.oauth_token or "").strip()
        if self.mode == "mock":
            return None
        if self.mode == "live":
            if not effective_token:
                raise SwiggyMcpError(
                    "SWIGGY_MCP_MODE=live requires a Swiggy OAuth 2.1 Bearer token (none configured).",
                    status_code=401,
                )
            return effective_token
        return effective_token or None

    def _live_client(self, token: str, *, url: Optional[str] = None) -> SwiggyMcpClient:
        return SwiggyMcpClient(
            endpoint_url=url or self.food_url,
            oauth_token=token,
            transport=self._transport,
        )

    def get_status(self, request_token: Optional[str] = None) -> McpIntegrationStatusResponse:
        token = None if self.mode == "mock" else ((request_token or self.oauth_token or "").strip() or None)
        is_live = token is not None and self.mode in ("live", "auto")
        return McpIntegrationStatusResponse(
            mode=self.mode,
            active_provider="live_swiggy_mcp" if is_live else "mock_swiggy_mcp_adapter",
            is_mock=not is_live,
            oauth_token_configured=bool(token),
            food_endpoint=self.food_url,
            dineout_endpoint=self.dineout_url,
            unified_endpoint="https://mcp.swiggy.com/mcp",
            staging_endpoint_pattern="https://mcp-staging.swiggy.com/{server} (invite-only after /access review)",
            auth_protocol="OAuth 2.1 with PKCE + RFC 7591 Dynamic Client Registration (phone + OTP consent)",
            v1_cart_cap_inr=1000.0,
            supported_in_mcp=[
                "Saved delivery address discovery & geocoded creation (get_addresses, create_address, delete_address)",
                "Restaurant search & availability checking (search_restaurants)",
                "Category-paginated menus & dish search (get_restaurant_menu, search_menu)",
                "Single-user single-restaurant cart mutations, coupons & pricing (update_food_cart, get_food_cart, flush_food_cart, fetch_food_coupons, apply_food_coupon)",
                "COD / UPI / SwiggyPay checkout with explicit user confirmation (place_food_order, get_payment_options, check_payment_status, confirm_order)",
                "Live order & delivery tracking (get_food_orders, get_food_order_details, track_food_order, get_food_delivery_status)",
                "Dineout table discovery & booking (search_restaurants_dineout, get_available_slots, book_table)",
            ],
            unsupported_in_mcp=[
                "Multi-student pooled hostel carts or split-delivery-fee pooling across multiple accounts",
                "Batch open/cutoff timers, minimum-guarantee subsidies, or scheduled group delivery slots",
                "In-MCP food order cancellation (Swiggy docs instruct calling Swiggy customer care 080-67466729)",
                "Non-veg-only dish filter (vegFilter only supports veg-only=1 or mixed=0)",
                "Server-side idempotency on place_food_order or orders exceeding the INR 1000 v1 cap",
                "Public unauthenticated sandbox (live/staging require OAuth 2.1 PKCE + invite allowlisting)",
            ],
            custom_mess_rescue_features=[
                "AI Mess Menu Intelligence (OCR / Gemini Vision upload & representative verification)",
                "Mess Skip-Risk Prediction ML Engine (scikit-learn batch timing recommendations)",
                "Hostel-based Pooled Batching Engine (multi-student single-restaurant single-drop trips)",
                "Dynamic Pooled Delivery Fee & Minimum-Guarantee Subsidy Calculator",
                "Mess Rescue Pass Subscriptions, DineCash Rewards, Streaks & Ops Analytics",
            ],
            official_docs_url="https://mcp.swiggy.com/builders/llms.txt",
        )

    async def list_tools(
        self,
        server: Literal["food", "dineout"] = "food",
        request_token: Optional[str] = None,
    ) -> McpToolsListResponse:
        token = self._use_live(request_token)
        catalog = OFFICIAL_FOOD_TOOLS if server == "food" else OFFICIAL_DINEOUT_TOOLS
        if not token:
            return McpToolsListResponse(
                server=server,
                provider=MockSwiggyMcpAdapter.PROVIDER,
                is_mock=True,
                tools=catalog,
            )
        endpoint = self.food_url if server == "food" else self.dineout_url
        live_tools = await self._live_client(token, url=endpoint).list_tools()
        mapped: List[McpToolDefinition] = []
        for t in live_tools:
            schema = t.get("inputSchema") or {}
            props = schema.get("properties") or {}
            reqs = list(schema.get("required") or [])
            opts = [k for k in props.keys() if k not in reqs]
            mapped.append(
                McpToolDefinition(
                    name=t["name"],
                    server=server,
                    endpoint=endpoint,
                    stage="live",
                    behaviour="read-only",
                    description=t.get("description") or "",
                    required_params=reqs,
                    optional_params=opts,
                )
            )
        return McpToolsListResponse(
            server=server,
            provider="live_swiggy_mcp",
            is_mock=False,
            tools=mapped,
        )

    async def get_addresses(self, request_token: Optional[str] = None) -> McpAddressesResponse:
        token = self._use_live(request_token)
        if not token:
            data = self._mock.get_addresses()
            return McpAddressesResponse(
                addresses=[McpAddressItem(**a) for a in data["addresses"]],
                defaultAddressId=(data.get("resolution") or {}).get("defaultAddressId"),
                is_mock=True,
                provider=MockSwiggyMcpAdapter.PROVIDER,
            )
        data = await self._live_client(token).call_tool("get_addresses", {})
        return McpAddressesResponse(
            addresses=[McpAddressItem(**a) for a in (data.get("addresses") or [])],
            defaultAddressId=(data.get("resolution") or {}).get("defaultAddressId"),
            is_mock=False,
            provider="live_swiggy_mcp",
        )

    async def search_restaurants(
        self,
        *,
        query: str,
        address_id: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        offset: Optional[int] = None,
        request_token: Optional[str] = None,
    ) -> McpRestaurantSearchResponse:
        token = self._use_live(request_token)
        if not token:
            data = self._mock.search_restaurants(query)
            return McpRestaurantSearchResponse(
                query=query,
                restaurants=[McpRestaurantSummary(**r) for r in data["restaurants"]],
                dishes=[McpMenuItemSummary(**d) for d in data["dishes"]],
                totalRestaurants=data.get("totalRestaurants"),
                hasMore=bool(data.get("hasMore")),
                nextOffset=data.get("nextOffset"),
                is_mock=True,
                provider=MockSwiggyMcpAdapter.PROVIDER,
                boundary_note="Simulated Swiggy MCP discovery adapter (no live Swiggy OAuth session). Hostel pooled pricing is calculated separately by Mess Rescue.",
            )

        args: Dict[str, Any] = {"query": query}
        if address_id:
            args["addressId"] = address_id
        elif latitude is not None and longitude is not None:
            args["latitude"] = latitude
            args["longitude"] = longitude
        if offset is not None:
            args["offset"] = offset
        data = await self._live_client(token).call_tool("search_restaurants", args)
        return McpRestaurantSearchResponse(
            query=data.get("query", query),
            restaurants=[McpRestaurantSummary(**r) for r in (data.get("restaurants") or [])],
            dishes=[McpMenuItemSummary(**d) for d in (data.get("dishes") or [])],
            totalRestaurants=data.get("totalRestaurants"),
            hasMore=bool(data.get("hasMore")),
            nextOffset=data.get("nextOffset"),
            is_mock=False,
            provider="live_swiggy_mcp",
            boundary_note="Live Swiggy MCP discovery response via OAuth 2.1 user session. Mess Rescue applies hostel pooling rules separately.",
        )

    async def get_restaurant_menu(
        self,
        *,
        restaurant_id: str,
        address_id: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        page: int = 1,
        page_size: int = 5,
        request_token: Optional[str] = None,
    ) -> McpRestaurantMenuResponse:
        token = self._use_live(request_token)
        if not token:
            data = self._mock.get_restaurant_menu(restaurant_id, page=page, page_size=page_size)
            return McpRestaurantMenuResponse(
                restaurant=data["restaurant"],
                categories=[McpMenuCategory(**c) for c in data["categories"]],
                totalCategories=data["totalCategories"],
                page=data["page"],
                pageSize=data["pageSize"],
                hasMore=data["hasMore"],
                is_mock=True,
                provider=MockSwiggyMcpAdapter.PROVIDER,
                boundary_note="Simulated Swiggy MCP get_restaurant_menu output.",
            )

        args: Dict[str, Any] = {
            "restaurantId": restaurant_id,
            "page": page,
            "pageSize": min(max(page_size, 1), 8),
        }
        if address_id:
            args["addressId"] = address_id
        elif latitude is not None and longitude is not None:
            args["latitude"] = latitude
            args["longitude"] = longitude
        data = await self._live_client(token).call_tool("get_restaurant_menu", args)
        cats: List[McpMenuCategory] = []
        for cat in data.get("categories") or []:
            flat_items = list(cat.get("items") or [])
            for sub in cat.get("subcategories") or []:
                flat_items.extend(sub.get("items") or [])
            cats.append(
                McpMenuCategory(
                    title=cat.get("title", "Menu"),
                    categoryId=cat.get("categoryId"),
                    totalItems=cat.get("totalItems"),
                    hasMoreItems=cat.get("hasMoreItems"),
                    items=[McpMenuItemSummary(**i) for i in flat_items],
                )
            )
        return McpRestaurantMenuResponse(
            restaurant=data.get("restaurant") or {"id": restaurant_id},
            categories=cats,
            totalCategories=int(data.get("totalCategories") or len(cats)),
            page=int(data.get("page") or page),
            pageSize=int(data.get("pageSize") or page_size),
            hasMore=bool(data.get("hasMore")),
            is_mock=False,
            provider="live_swiggy_mcp",
            boundary_note="Live Swiggy MCP get_restaurant_menu output.",
        )

    async def search_menu(
        self,
        *,
        query: str,
        restaurant_id: Optional[str] = None,
        address_id: Optional[str] = None,
        veg_filter: Optional[int] = None,
        offset: Optional[int] = None,
        request_token: Optional[str] = None,
    ) -> McpMenuSearchResponse:
        token = self._use_live(request_token)
        if not token:
            data = self._mock.search_menu(query, restaurant_id=restaurant_id, veg_filter=veg_filter)
            return McpMenuSearchResponse(
                query=query,
                restaurantIdOfAddedItem=data.get("restaurantIdOfAddedItem"),
                items=[McpMenuItemSummary(**i) for i in data["items"]],
                totalItems=data["totalItems"],
                hasMore=data["hasMore"],
                is_mock=True,
                provider=MockSwiggyMcpAdapter.PROVIDER,
            )

        args: Dict[str, Any] = {"query": query}
        if restaurant_id:
            args["restaurantIdOfAddedItem"] = restaurant_id
        if address_id:
            args["addressId"] = address_id
        if veg_filter in (0, 1):
            args["vegFilter"] = veg_filter
        if offset is not None:
            args["offset"] = offset
        data = await self._live_client(token).call_tool("search_menu", args)
        return McpMenuSearchResponse(
            query=data.get("query", query),
            restaurantIdOfAddedItem=data.get("restaurantIdOfAddedItem"),
            items=[McpMenuItemSummary(**i) for i in (data.get("items") or [])],
            totalItems=int(data.get("totalItems") or 0),
            hasMore=bool(data.get("hasMore")),
            nextOffset=data.get("nextOffset"),
            is_mock=False,
            provider="live_swiggy_mcp",
        )

    @staticmethod
    def _format_cart_response(
        raw: Dict[str, Any],
        *,
        is_mock: bool,
        provider: str,
        tool_used: str,
    ) -> McpCartResponse:
        cart_data = raw.get("data") if isinstance(raw.get("data"), dict) else raw
        pricing_raw = cart_data.get("pricing") or {}
        offers_raw = cart_data.get("offers") or {}
        to_pay = float(pricing_raw.get("to_pay") or 0.0)
        return McpCartResponse(
            cart_id=cart_data.get("cart_id"),
            restaurant=cart_data.get("restaurant"),
            items=[McpCartLineItem(**i) for i in (cart_data.get("items") or [])],
            item_count=int(cart_data.get("item_count") or 0),
            pricing=McpCartPricing(
                item_total=float(pricing_raw.get("item_total") or 0.0),
                delivery_charge=float(pricing_raw.get("delivery_charge") or 0.0),
                delivery_charge_strikeoff=pricing_raw.get("delivery_charge_strikeoff"),
                taxes_and_charges=float(pricing_raw.get("taxes_and_charges") or 0.0),
                to_pay=to_pay,
            ),
            offers=McpCartOffers(
                coupon_applied=offers_raw.get("coupon_applied") if (offers_raw.get("coupon_discount") or 0) > 0 else None,
                coupon_discount=float(offers_raw.get("coupon_discount") or 0.0),
                free_delivery_applied=bool(offers_raw.get("free_delivery_applied")),
            ),
            exceeds_v1_cap_inr_1000=to_pay > 1000.0,
            is_mock=is_mock,
            provider=provider,
            tool_used=tool_used,
            boundary_note=(
                "Swiggy MCP manages only single-user, single-restaurant carts (INR 1000 v1 cap). "
                "Mess Rescue hostel pool fees & batch splits are calculated outside MCP."
            ),
        )

    async def update_food_cart(
        self,
        *,
        user_id: str,
        payload: McpCartUpdateRequest,
        request_token: Optional[str] = None,
    ) -> McpCartResponse:
        token = self._use_live(request_token)
        if not token:
            raw = self._mock.update_food_cart(user_id, payload)
            return self._format_cart_response(
                raw,
                is_mock=True,
                provider=MockSwiggyMcpAdapter.PROVIDER,
                tool_used="update_food_cart -> get_food_cart",
            )

        client = self._live_client(token)
        cart_args: Dict[str, Any] = {
            "restaurantId": payload.restaurantId,
            "cartItems": [item.model_dump(exclude_none=True) for item in payload.cartItems],
        }
        if payload.addressId:
            cart_args["addressId"] = payload.addressId
        elif payload.latitude is not None and payload.longitude is not None:
            cart_args["latitude"] = payload.latitude
            cart_args["longitude"] = payload.longitude
        if payload.restaurantName:
            cart_args["restaurantName"] = payload.restaurantName
        if payload.cutleryOptIn is not None:
            cart_args["cutleryOptIn"] = payload.cutleryOptIn

        await client.call_tool("update_food_cart", cart_args)
        # Official doc requirement: follow update_food_cart immediately with get_food_cart
        cart_raw = await client.call_tool(
            "get_food_cart",
            {"addressId": payload.addressId or "", "restaurantName": payload.restaurantName or ""},
        )
        return self._format_cart_response(
            cart_raw,
            is_mock=False,
            provider="live_swiggy_mcp",
            tool_used="update_food_cart -> get_food_cart",
        )

    async def get_food_cart(
        self,
        *,
        user_id: str,
        address_id: str,
        restaurant_name: Optional[str] = None,
        request_token: Optional[str] = None,
    ) -> McpCartResponse:
        token = self._use_live(request_token)
        if not token:
            raw = self._mock.get_food_cart(user_id, address_id)
            return self._format_cart_response(
                raw,
                is_mock=True,
                provider=MockSwiggyMcpAdapter.PROVIDER,
                tool_used="get_food_cart",
            )
        raw = await self._live_client(token).call_tool(
            "get_food_cart",
            {"addressId": address_id, **({"restaurantName": restaurant_name} if restaurant_name else {})},
        )
        return self._format_cart_response(
            raw,
            is_mock=False,
            provider="live_swiggy_mcp",
            tool_used="get_food_cart",
        )

    async def flush_food_cart(self, *, user_id: str, request_token: Optional[str] = None) -> Dict[str, Any]:
        token = self._use_live(request_token)
        if not token:
            res = self._mock.flush_food_cart(user_id)
            return {**res, "is_mock": True, "provider": MockSwiggyMcpAdapter.PROVIDER, "tool_used": "flush_food_cart"}
        res = await self._live_client(token).call_tool("flush_food_cart", {})
        return {**res, "is_mock": False, "provider": "live_swiggy_mcp", "tool_used": "flush_food_cart"}

    async def place_food_order(
        self,
        *,
        user_id: str,
        payload: McpPlaceOrderRequest,
        request_token: Optional[str] = None,
    ) -> McpPlaceOrderResponse:
        if not payload.userConfirmed:
            raise SwiggyMcpError(
                "Explicit user confirmation (userConfirmed=true) is required before calling place_food_order.",
                status_code=400,
            )
        token = self._use_live(request_token)
        if not token:
            data = self._mock.place_food_order(user_id, payload)
            return McpPlaceOrderResponse(
                orderId=data.get("orderId"),
                status=data["status"],
                normalizedStatus=data["normalizedStatus"],
                restaurantName=data.get("restaurantName"),
                totalAmount=data.get("totalAmount"),
                estimatedDelivery=data.get("estimatedDelivery"),
                deliveryAddress=data.get("deliveryAddress"),
                paymentMethod=payload.paymentMethod,
                items=data.get("items") or [],
                is_mock=True,
                provider=MockSwiggyMcpAdapter.PROVIDER,
                warning="SIMULATED ORDER ONLY — mock_swiggy_mcp_adapter executed; no real Swiggy order or charge occurred.",
            )

        client = self._live_client(token)
        cart = await self.get_food_cart(user_id=user_id, address_id=payload.addressId, request_token=token)
        if cart.exceeds_v1_cap_inr_1000:
            raise SwiggyMcpError(
                f"Cart to_pay INR {cart.pricing.to_pay} exceeds Swiggy Builders Club INR 1000 cap.",
                status_code=400,
            )
        args: Dict[str, Any] = {
            "addressId": payload.addressId,
            "paymentMethod": payload.paymentMethod,
        }
        if payload.noteToRestaurant:
            args["noteToRestaurant"] = payload.noteToRestaurant
        if payload.intentApp:
            args["intentApp"] = payload.intentApp
        if payload.generateUPIQR is not None:
            args["generateUPIQR"] = payload.generateUPIQR

        data = await client.call_tool("place_food_order", args, max_attempts=1)
        return McpPlaceOrderResponse(
            orderId=data.get("orderId"),
            status=str(data.get("status") or "UNKNOWN"),
            normalizedStatus=str(data.get("normalizedStatus") or "pending"),
            restaurantName=data.get("restaurantName"),
            totalAmount=float(data["totalAmount"]) if data.get("totalAmount") is not None else None,
            estimatedDelivery=data.get("estimatedDelivery"),
            deliveryAddress=data.get("deliveryAddress"),
            paymentMethod=str(data.get("paymentMethod") or payload.paymentMethod),
            items=data.get("items") or [],
            is_mock=False,
            provider="live_swiggy_mcp",
            warning="Live Swiggy MCP place_food_order executed under user OAuth session.",
        )
