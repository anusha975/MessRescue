# Mess Rescue — Final Demonstration Script

Use this step-by-step live walkthrough (estimated 6–8 minutes) to showcase all platform capabilities end-to-end.

## Pre-Demo Check (30 seconds)
1. Start backend (`uvicorn app.main:app --port 8000`) and verify `GET http://localhost:8000/health/ready` returns `200 OK` (`database: connected`).
2. Start frontend (`npm run dev` on `http://localhost:5173`).

---

## Act 1 — Student Registration & Hostel-Scoped RBAC (1 min)
1. Open `http://localhost:5173/register` and highlight **Hostel Selection** (`Nilgiri Hostel NLG-AB`, `Sahyadri SHY-02`, `Vindhya VND-PG`).
2. Switch to `/login` and sign in as **Student** (`student@messrescue.demo`), demonstrating role-based redirection to `/student`.

## Act 2 — AI Mess Menu Intelligence & Verification Screen (1 min)
1. Switch persona to **Hostel Rep** (`rep@messrescue.demo`) -> `/hostel-rep` -> open **Menu Verification** (`/menu-verification`).
2. Upload a weekly mess menu JPG/PNG/PDF (`POST /api/v1/menus/extract`).
3. Point out the **Human-in-the-Loop Verification Gate**: extracted JSON shows validation flags (missing days, duplicate dishes, or non-veg dish marked `vegetarian`), and students cannot see the menu until the rep edits and clicks **Verify & Publish** (`/weekly-menu`).

## Act 3 — ML Skip-Risk Prediction & Opening a Pooled Batch (1 min)
1. On `/skip-risk`, inspect Monday Dinner skip probability (`> 0.70`, High risk) and recommended batch-opening window.
2. From `/hostel-rep`, open a pooled backup batch (`POST /api/batches`) for **Hyderabad Biryani House** (`KITSW Hostel A`, `8:00 PM` slot, single drop point).

## Act 4 — Student Discovery, AI Assistant, Live Pooling & Dynamic Fees (2 min)
1. Sign back in as **Student** (`/student`):
   - Visit **AI Food Assistant** (`/assistant`) and submit: *"I want vegetarian food under ₹110 without much spice."* Show grounded DB dishes (`Veg Meals`, `Curd Rice`, `Paneer Rice`) matched against open hostel pools.
   - Open **Partner Restaurants** (`/restaurants`), expand **Swiggy MCP Integration Gateway**, and click **Inspect Swiggy MCP** to show `Frontend → FastAPI /api/v1/mcp/* → SwiggyMcpClient`, clearly contrasting simulated Swiggy MCP discovery/cart vs. Mess Rescue's custom pooling engine.
   - Add dishes, go to **Slot & Drop Point** (`/slot-drop`), then **Live Pool Meter** (`/pool-meter`), demonstrating live delivery fee reduction (e.g., ₹40 solo vs. pooled fee tier breakdown + Pass discount).

## Act 5 — Checkout, Tracking, Cancellation & Retention (1 min)
1. Proceed to **Checkout** (`/checkout`), complete **Sandbox Payment** (explicitly labeled prototype simulation), and land on **Order Tracking** (`/tracking` -> `/orders/:orderId`).
2. Show the 9-state visual progress tracker (`Waiting for batch` -> `Batch confirmed` -> ... -> `Delivered`), plus pre-cutoff cancellation removing the order cleanly from pool calculations.
3. Visit **Mess Rescue Pass** (`/pass`) showing Weekly (₹29) / Monthly (₹99) subscriptions, DineCash rewards wallet, streak tracker, and **Weekend Dineout Group Splitter** (4–6 friends).

## Act 6 — Restaurant Partner & Swiggy Operations Dashboard (1 min)
1. Sign in as **Restaurant Partner** (`/restaurant-dashboard`) to show single-restaurant trip isolation and batch fulfillment status progression.
2. Sign in as **Swiggy Ops Admin** (`/ops-dashboard`) across all 6 dashboard sections (Overview, Demand Forecasting, Batch Analytics, Restaurant SLA, Financial Savings & Pass Conversion, Test vs. Control Pilot Performance) and click **Export CSV**.
