# Mess Rescue — Innovation Challenge Pitch, Live Demo & Evaluation Pack

---

## 1. 3-Minute Live Product Demonstration Script

**Scenario Loaded**: `1 Hostel (Nilgiri Hostel · Block A & B)` · `100 Registered Students` · `3 Restaurant Partners (Deccan Handi & Biryani, Wok & Roll Express, Dilli Tandoor & Thali Co.)` · `7-Day Verified Mess Menu` · `Multiple Delivery Slots (7:45 PM / 8:15 PM / 8:30 PM / 9:00 PM)`.

- **0:00 – 0:25 | The Problem & Landing Hook (`/`)**
  Show the Nilgiri Tonight Alert: tonight's dinner (*Lauki Chana Dal & Cabbage Matar*) triggers a **78% Skip-Risk Prediction (78 out of 100 students skipping)** — without pooling, ~78 solo Swiggy orders hit the gate at 8 PM paying ₹45–₹52 each.
- **0:25 – 1:00 | Steps 1–4: Hostel Rep AI Menu Upload + Skip Prediction (`/hostel-rep` -> `/menu-verification`)**
  Upload a weekly mess menu (`JPG/PNG/PDF`) into `POST /api/v1/menus/extract`. Show structured extraction + validator detection (missing days, duplicate dishes, non-veg misclassification). Click **Verify & Publish** (human-in-the-loop gate), inspect ML Skip-Risk scores across the 7 days, and open tonight's pooled backup meal batches across multiple slots.
- **1:00 – 2:00 | Steps 5–8: Student Discovery, Dynamic Pooling & Checkout (`/student` -> `/tonight-batch` -> `/pool-meter` -> `/checkout`)**
  Switch to **Student** (`student@messrescue.demo`). Open **AI Food Assistant** (`"vegetarian food under ₹110 without much spice"` -> grounded dishes from partner kitchens). Inspect **Live Pool Meter**: show how joining the same restaurant-specific pool drops delivery cost tier-by-tier from ₹49 solo down to ₹12 -> ₹5. Complete checkout via the clearly labeled **Sandbox Payment Simulator** (`Waiting for batch`).
- **2:00 – 2:35 | Steps 9–10: Consolidated Kitchen Demand & Real-Time Tracking (`/restaurant-dashboard` -> `/tracking`)**
  Switch to **Restaurant Partner** (`Deccan Handi & Biryani`), showing all pooled dinner tickets consolidated into one prep crate (`Bulk Kitchen Prep Tally`), then click **Confirm Bulk Prep -> Hand Off to Swiggy Rider**. Switch back to Student **Track Order** (`/orders/:id`) to show the synchronized 9-state progress tracker (`Delivered`).
- **2:35 – 3:00 | Step 11: Swiggy Operations Impact & MCP Architecture (`/ops-dashboard` & `/restaurants` MCP Inspector)**
  Switch to **Swiggy Ops HQ**: display consolidated orders per rider trip, student delivery fee savings, ML calibration, and Test vs. Control pilot metrics. Highlight the decoupled `SwiggyMcpDiscoveryPanel` (`Frontend → FastAPI → SwiggyMcpClient`) cleanly separating official MCP tools from Mess Rescue's custom pooling engine.

---

## 2. 5-Slide Executive Business Pitch

| Slide | Headline | Key Points & Metrics |
| --- | --- | --- |
| **Slide 1: Problem** | **Mess Skips Create Expensive Campus Micro-Surges** | When hostel mess dinner is unpopular, 60–80% of students independently order delivery inside the same 45-minute window — inflating student fees (₹45–₹52/order) and burning rider capacity on dozens of 2 km single-order trips. |
| **Slide 2: Solution** | **Predict First. Pool Before Peak. Dispatch One Crate.** | Mess Rescue uses Vision AI + scikit-learn skip prediction on verified weekly mess menus to pre-open restaurant-specific hostel pools ahead of dinner rush, dropping fees from ₹49 down to ₹5 per order as batch count grows. |
| **Slide 3: AI Advantage** | **Two-Layer Campus Demand Intelligence** | (1) Gemini Vision / PDF parser + deterministic rule validator turns paper/PDF menus into structured signals with a mandatory Hostel Rep verification gate. (2) ML skip classifier forecasts high-skip meals (Low/Medium/High) and pairs with a grounded Food Assistant. |
| **Slide 4: Unit Economics** | **Margin-Positive for Swiggy, Restaurants & Students** | Solo trip cost/subsidy inefficiency turns profitable at batch size >= 10: a 20-order batch (~₹3,500 GMV, ₹100 total rider cost = ₹5/order) beats solo unit economics while saving each student ₹35–₹44 per meal. |
| **Slide 5: Pilot & Roadmap** | **4-Week 100-Student Campus Cohort Rollout** | Week 1 onboard 1 hostel + 3 partners -> Weeks 2–3 measure Test vs. Control incremental order frequency, batch fill rate & rider efficiency -> Week 4 expand to multi-hostel clusters & enterprise Swiggy Delegated Auth. |

---

## 3. Technical Architecture & Working vs. Simulated Separation

- **End-to-End Flow**: `React 18 SPA (Vite Code-Split)` → `FastAPI Backend (Rate Limiting, Security Headers, JWT/RBAC, JSON Logs)` → `Async PostgreSQL / Supabase RLS` + `scikit-learn ML Pipeline` + `Swiggy MCP Proxy`.
- **Actual Working Local / Backend Capabilities**:
  - Real FastAPI REST + authenticated WebSocket backend (`118` OpenAPI operations).
  - Real JWT verification & multi-role RBAC scoping (`student`, `hostel_rep`, `restaurant_partner`, `ops_admin`) + Postgres Row Level Security SQL (`001`–`010`).
  - Real magic-byte upload validation, menu rule validation engine, and mandatory verification gate before student visibility.
  - Real `scikit-learn` baseline comparison & prediction pipeline (`LogisticRegression`, `RandomForest`, `GradientBoosting`).
  - Real concurrency-locked pooled batch engine (`with_for_update` + partial unique index `uq_batch_orders_active_student` + per-batch async lock), dynamic fee calculator, and verified 9-state order lifecycle machine.
  - Real Streamable HTTP JSON-RPC 2.0 `SwiggyMcpClient` (`initialize`, `Mcp-Session-Id` reuse, SSE parsing, `429 Retry-After` handling).
- **Explicitly Labeled Simulated Integrations (Prototype Boundaries)**:
  - **Sandbox Payment Gateway**: Simulated UPI / Wallet / Campus Credits (`SBX-TXN-*`); never collects real card/UPI credentials.
  - **Local Demo Sandbox Login**: 1-click role switcher active only when Supabase cloud keys are absent (`authMode: "demo_sandbox"`).
  - **Swiggy MCP Mock Adapter (`mock_swiggy_mcp_adapter`)**: Used when no Swiggy user OAuth 2.1 PKCE Bearer token is present (`is_mock: true`).
  - **Menu Vision Fallback**: Deterministic PDF text / sample OCR draft when server `GEMINI_API_KEY` is blank.

---

## 4. AI Innovation Explanation
1. **Menu-to-Demand Causal Chain**: Instead of reacting after 7:30 PM cart abandonment begins, Mess Rescue extracts structured dish/category metadata from hostel mess schedules *before* mealtime and feeds dish popularity, day-of-week, and rating history into skip-risk classification.
2. **Strict Anti-Hallucination & Safety Rails**:
   - Extracted OCR menus never publish silently — validation detects missing days, duplicate dishes, and non-veg keyword misclassifications (`chicken`, `egg`, `fish`, etc.) and blocks publishing until corrected by the Hostel Rep.
   - The Food Recommendation Assistant enforces deterministic budget/veg/spice extraction and retrieves exclusively verified, in-stock partner menu items and active hostel batches.

---

## 5. Unit Economics Model (100-Student Nilgiri Cohort Benchmark)
Assuming average basket AOV = **₹175**, partner commission ~20% (**₹35** gross take per order), single-order rider payout **₹40**, and multi-order single-drop batch rider payout **₹100**:

| Fulfillment Mode | Orders / Trip | Total Rider Cost | Rider Cost / Student | Student Delivery Fee | Net Delivery Economics / Order | Student Savings |
| --- | --- | --- | --- | --- | --- | --- |
| **Solo Standard Delivery** | 1 | ₹40 | ₹40.00 | ₹40 – ₹49 | Tight / Low density | ₹0 |
| **Warm Pool Tier** | 8 | ₹85 | ₹10.63 | ₹25 | Profitable + Lowers CAC | ₹20 – ₹24 |
| **Mega Rescue Tier** | 20 | ₹100 | **₹5.00** | **₹5** (₹0 Pass above threshold) | Self-sustaining rider consolidation | **₹35 – ₹44** |

- **Restaurant Partner Economics**: Converting 20 chaotic 1-dish tickets across 45 minutes into 1 consolidated bulk prep ticket reduces prep variance and packaging errors without increasing kitchen peak load.
- **Retention Flywheel**: Weekly (₹29) / Monthly (₹99) Mess Rescue Pass converts sporadic solo buyers into habitual 4+ meals/month poolers.

---

## 6. Pilot Implementation Strategy (4-Week Campus Validation)
- **Hostel Cohort**: Nilgiri Hostel (`100` registered students) as **Test** vs. matched control floor/hostel (**Control**).
- **Phase 1 (Days 1–5)**: Hostel Rep uploads weekly menu; onboard 3 anchor partner kitchens (`<= 2.6 km` radius) and configure drop racks at `Main Security Porch`, `Night Canteen Courtyard`, and `Block B Lift Lobby`.
- **Phase 2 (Days 6–21)**: Pre-open 2–3 evening dinner batches automatically whenever `skip_probability >= 0.65`; calibrate predicted skips against actual mess headcount and batch fill rates.
- **Phase 3 (Days 22–28)**: Measure incremental orders/student/week, delivery cost per order (`test` vs `control`), Pass conversion rate, and 4-week retention on `SwiggyOpsDashboard`.

---

## 7. Known Limitations & Future Improvements
1. **Swiggy MCP v1 Limits**: Swiggy Builders Club v1 caps `place_food_order` at **₹1000 per single-user cart** and does not expose multi-account pooling or in-MCP order cancellation. Multi-student checkout requires enterprise Swiggy Delegated Auth or direct partner OMS integration.
2. **Real Historical Training Data**: Current ML training uses calibrated synthetic-plus-seed records; deploying across a real campus requires logging 4+ weeks of observed mess turnout (`actual_skips`) for site-specific model retraining.
3. **Horizontal Rate Limiter & Realtime**: Current rate limiter uses in-memory sliding windows (per worker); multi-instance Kubernetes/Render scaling should back the rate limiter and WebSocket pub/sub with **Redis**.
4. **Live Payment & Rider Telemetry**: Replace the sandbox payment simulator with PCI-compliant Razorpay/Swiggy UPI intents and real rider GPS webhook updates.
