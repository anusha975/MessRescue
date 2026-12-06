# Swiggy MCP Integration Investigation & Architecture — Mess Rescue

## 1. Official Swiggy Builders Club Documentation Investigated
All findings below were verified directly against Swiggy's live Builders Club documentation index and markdown specs:
- Documentation index: `https://mcp.swiggy.com/builders/llms.txt`
- Protocol & SDK connection: `https://mcp.swiggy.com/builders/docs/build/connect-with-mcp-sdk.md`
- Structured tool output parsing: `https://mcp.swiggy.com/builders/docs/build/read-tool-results.md`
- Food ordering recipe: `https://mcp.swiggy.com/builders/docs/build/recipes/order-food.md`
- UPI checkout flow: `https://mcp.swiggy.com/builders/docs/build/recipes/pay-with-upi.md`
- Authentication (OAuth 2.1 + PKCE): `https://mcp.swiggy.com/builders/docs/start/authenticate.md`
- Access, staging & onboarding: `https://mcp.swiggy.com/builders/docs/operate/access.md`
- Rate limits & session hygiene: `https://mcp.swiggy.com/builders/docs/operate/rate-limits.md`
- Error handling & retries: `https://mcp.swiggy.com/builders/docs/reference/errors.md`, `build/ship-to-production.md`

---

## 2. Actual MCP Server Configuration

Swiggy exposes four domain-specific MCP servers plus a unified gateway over **Streamable HTTP JSON-RPC 2.0**:

| Domain | Production Endpoint | Staging Endpoint (Invite-Only) | Scope / Relevance to Mess Rescue |
| --- | --- | --- | --- |
| **Swiggy Food** | `https://mcp.swiggy.com/food` | `https://mcp-staging.swiggy.com/food` | Restaurant discovery, menu browse/search, single-user cart, coupons, checkout, live tracking (20 tools) |
| **Swiggy Dineout** | `https://mcp.swiggy.com/dineout` | `https://mcp-staging.swiggy.com/dineout` | Dining table search, slot check, group booking (11 tools — relevant to weekend Dineout outing discovery) |
| **Swiggy Instamart** | `https://mcp.swiggy.com/im` | `https://mcp-staging.swiggy.com/im` | Quick-commerce groceries (out of scope for mess rescue meals) |
| **Swiggy Scenes** | `https://mcp.swiggy.com/scenes` | `https://mcp.swiggy.com/scenes` | Events & shows ticketing (out of scope) |
| **Unified Endpoint** | `https://mcp.swiggy.com/mcp` | — | Combined Streamable HTTP MCP gateway |

### AI Client / MCP Config Example (`use-in-ai-client.md`)
```json
{
  "mcpServers": {
    "swiggy-food": {
      "command": "npx",
      "args": ["mcp-remote", "https://mcp.swiggy.com/food"]
    },
    "swiggy-dineout": {
      "command": "npx",
      "args": ["mcp-remote", "https://mcp.swiggy.com/dineout"]
    }
  }
}
```
Wire headers required by Streamable HTTP JSON-RPC 2.0:
- `Authorization: Bearer <user_oauth_access_token>`
- `Content-Type: application/json`
- `Accept: application/json, text/event-stream`
- `Mcp-Session-Id` returned by `initialize` and reused across tool invocations (`tools/list`, `tools/call`).

---

## 3. Complete Swiggy Food & Dineout MCP Tool Inventory

### 3.1 Swiggy Food MCP Server (`https://mcp.swiggy.com/food` — 20 Tools)

| Stage | Tool | Behaviour | Required Parameters | Optional Parameters | Output Schema Highlights (`structuredContent`) |
| --- | --- | --- | --- | --- | --- |
| Discover | `get_addresses` | read-only | — | `page`, `pageSize`, `explicitAddressId`, `selectedAddressId`, `latitude`, `longitude` | `addresses[]` (`id`, `addressLine`, `addressCategory`), `pagination`, `resolution.defaultAddressId` |
| Discover | `create_address` | mutating | `fullAddress`, `addressLine`, `addressLine2`, `city`, `postalCode`, `userName`, `userPhone` | `locality`, `latitude`, `longitude`, `addressCategory`, `addressTag`, `receiverName`, `receiverPhone` | Created `addressId` (geocoded automatically if lat/lng omitted) |
| Discover | `delete_address` | mutating | `addressId` | — | Deletion status |
| Discover | `search_restaurants` | read-only | `query` | `addressId`, `latitude`, `longitude`, `offset` | `restaurants[]` (`id`, `name`, `cuisines`, `avgRating`, `distanceKm`, `deliveryTimeMinutes`, `availabilityStatus`), `dishes[]`, `nextOffset`, `hasMore` |
| Discover | `get_restaurant_menu` | read-only | `restaurantId` | `addressId`, `latitude`, `longitude`, `page`, `pageSize` (max 8 categories) | `restaurant`, `categories[]` (up to 10 items/category or nested `subcategories[]`), `totalCategories`, `hasMore` |
| Discover | `search_menu` | read-only | `query` | `addressId`, `latitude`, `longitude`, `restaurantIdOfAddedItem`, `vegFilter` (`0 \| 1`), `offset` | `items[]` (`menu_item_id`, `price`, `isVeg`, `inStock`, `variations`, `variantsV2`, `addons`), `totalItems`, `hasMore` |
| Cart | `update_food_cart` | mutating | `restaurantId`, `cartItems[]` | `addressId`, `latitude`, `longitude`, `restaurantName`, `cutleryOptIn` | `data.cart_id`, `data.restaurant`, `data.items[]`, `data.pricing`, `data.offers`, `valid_addons`, `modifier_issue` |
| Cart | `get_food_cart` | read-only | `addressId` | `restaurantName` | `data.pricing` (`item_total`, `delivery_charge`, `delivery_charge_strikeoff`, `taxes_and_charges`, `to_pay`), `data.offers` |
| Cart | `flush_food_cart` | mutating | — | — | Clears active user Food cart |
| Cart | `fetch_food_coupons` | read-only | `restaurantId`, `addressId` | `couponCode` | `coupon_sections[]` (COD-valid coupons when using COD path) |
| Cart | `apply_food_coupon` | mutating | `couponCode`, `addressId` | `cartId` | Updated cart pricing (`coupon_discount`) |
| Payment | `get_payment_options` | read-only | — | `addressId` | Available payment methods (`Cash`, `UPI`, `SwiggyPay`) |
| Order | `place_food_order` | mutating | `addressId` | `paymentMethod`, `intentApp`, `generateUPIQR`, `noteToRestaurant` | Cash/SwiggyPay: `orderId`, `status`, `normalizedStatus="success"`, `totalAmount`; UPI: `status="PENDING_PAYMENT"`, `paasId`, `upiIntentUrl`, `bridgeUrl` |
| Payment | `check_payment_status` | read-only | `paasId` | `orderId`, `addressId`, `cartId`, `lat`, `lng` | Terminal flags & payment state for in-flight UPI payment |
| Payment | `confirm_order` | mutating | `orderId`, `addressId`, `lat`, `lng` | `transactionId`, `paasId`, `cartId` | Finalized order confirmation after UPI success |
| Track | `get_food_orders` | read-only | `addressId` | `activeOnly`, `orderCount` | `orders[]` (critical check-before-retry fallback on timeouts) |
| Track | `get_food_order_details` | read-only | `orderId` | — | Itemized order breakdown and status |
| Track | `track_food_order` | read-only | — | `orderId` | `orders[].orderStatus`, `orders[].etaText` (poll >= 10s apart) |
| Track | `get_food_delivery_status` | read-only | `orderId` | — | Delivery partner tracking milestones |
| Support | `report_error` | mutating | `tool`, `errorMessage` | `domain`, `flowDescription`, `toolContext`, `userNotes` | Pre-filled Swiggy Builders diagnostic `mailto:` report |

### 3.2 Swiggy Dineout MCP Server (`https://mcp.swiggy.com/dineout` — 11 Tools)
`search_restaurants_dineout`, `render_restaurants_dineout`, `get_restaurant_details`, `get_available_slots`, `book_table`, `get_booking_status`, `create_cart`, `get_payment_options`, `check_payment_status`, `confirm_order`, `report_error`.

---

## 4. Result Envelope & Error Schema Handling
- `structuredContent` is the authoritative machine-readable JSON object (always populated on Food/Instamart; optional fallback to `content[0].text` JSON envelope on Dineout/Scenes).
- Errors arrive via:
  - HTTP `401` / JSON-RPC `-32001`: expired or missing OAuth session.
  - HTTP `429` (`Retry-After`) / JSON-RPC `-32000`: gateway rate cap hit (no `X-RateLimit-*` response headers exist).
  - HTTP `5xx` / JSON-RPC `-32603`: transient upstream failure (exponential backoff allowed ONLY on read/idempotent calls).
  - Tool envelope `"success": false` / `isError: true`: terminal business errors (closed restaurant, out-of-stock item, modifier mismatch).

---

## 5. Authentication Requirements & API Limitations

1. **OAuth 2.1 + PKCE (`start/authenticate.md`)**:
   - External callers use RFC 7591 Dynamic Client Registration (`POST /auth/register`), `GET /auth/authorize` (phone + OTP consent in browser), and `POST /auth/token` (PKCE S256).
   - Multi-tenant brokered consumer flows require enterprise **Delegated Auth** (`start/enterprise/delegated-auth.md`).
2. **Hard ₹1000 Order Cap (`order-food.md`)**:
   - Swiggy Builders Club v1 rejects `place_food_order` calls when cart `to_pay > ₹1000`. A 15-student Mess Rescue pooled batch (~₹1,800–₹3,500) cannot be submitted as a single MCP order under v1 limits.
3. **Single-User, Single-Restaurant Cart**:
   - `update_food_cart` belongs to one authenticated Swiggy user token and flushes automatically when switching `restaurantId`.
4. **Non-Idempotent Order Placement (`ship-to-production.md`)**:
   - `place_food_order` and `book_table` have **no server-side idempotency key**; callers must never auto-retry timeouts without checking `get_food_orders` first.
5. **No In-MCP Food Cancellation**:
   - `place_food_order.md` explicitly instructs directing cancellation requests to Swiggy customer care (`080-67466729`).
6. **Limited Dietary Filtering (`search_menu.md`)**:
   - `vegFilter` only supports `1` (pure veg) or `0` (mixed); there is no non-veg-only filter.

---

## 6. Sandbox vs. Staging vs. Production

- **Public Unauthenticated Sandbox**: **Does not exist.**
- **Local Development**: Builders test initially against `http://localhost` using a local stub adapter and record a working end-to-end screen capture.
- **Staging (`mcp-staging.swiggy.com/{server}`)**: **Invite-based.** Unlocked by applying at `https://mcp.swiggy.com/builders/access/` (or emailing `builders@swiggy.in` with OAuth redirect URIs, server scopes, QPS estimates, and demo video). Backed by seeded data with no real orders.
- **Production**: Enabled after >= 48 hours of green staging health checks.

---

## 7. Unsupported Operations & Strict Architectural Separation

### Architecture Wired in Mess Rescue
```text
React Frontend (SwiggyMcpDiscoveryPanel)
        │  (/api/v1/mcp/* with Supabase user JWT — zero Swiggy tokens in browser)
        ▼
FastAPI Backend (/api/v1/mcp/* & /api/mcp/*)
        │  SwiggyMcpService
        ├──► Live mode (when Bearer OAuth token present): SwiggyMcpClient (Streamable HTTP JSON-RPC 2.0) ──► https://mcp.swiggy.com/food
        └──► Prototype mode (default without Swiggy OAuth): MockSwiggyMcpAdapter (strictly labeled is_mock=true)
```

### Separation of Responsibilities

| Layer | Owned Capabilities |
| --- | --- |
| **Swiggy MCP / Mock Adapter** (`backend/app/services/swiggy_mcp_client.py`) | `get_addresses`, `search_restaurants`, `get_restaurant_menu`, `search_menu`, `update_food_cart`, `get_food_cart`, `flush_food_cart`, `place_food_order` (with mandatory `userConfirmed=true` + INR 1000 cap check). Every simulated response emits `"is_mock": true` and `"provider": "mock_swiggy_mcp_adapter"`. |
| **Custom Mess Rescue Backend** (separate services) | AI Mess Menu Extraction (`menus`), Skip-Risk ML Engine (`predictions`), Hostel-Based Pooled Batching & Cutoff Timers (`batches`), Dynamic Pooled Fee & Subsidy Engine (`fees`), Natural-Language Hybrid Recommender (`assistant`), Mess Rescue Pass / DineCash / Streaks (`retention`), Operations & Pilot Analytics (`analytics`). |
