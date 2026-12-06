# Mess Rescue — Architecture & Technical Specification

## 1. Requirements Analysis

### 1.1 Problem Statement
Hostel students frequently skip mess meals when menus are repetitive or unpopular. Because skip behavior clusters around the same meal slots, hundreds of students independently place solo delivery orders during peak meal windows. This leads to:
- High per-student delivery and surge fees.
- Unpredictable demand spikes for nearby restaurants.
- Inefficient single-order rider dispatches for Swiggy.

### 1.2 Functional Requirements
1. **Campus & Hostel Directory**: Multi-campus, multi-hostel support with meal timings (`breakfast`, `lunch`, `snacks`, `dinner`), student capacity, and geospatial coordinates.
2. **AI Mess Menu Ingestion**: Upload weekly mess menu images/PDFs; extract structured daily meals (`meal_date`, `meal_slot`, `dishes[]`, `cuisine_tags`, `veg_only`, `ai_confidence`) via a vision-capable LLM; enforce human-in-the-loop verification by a Hostel Representative before publication.
3. **ML Skip-Risk Prediction**: Predict `skip_probability` and `predicted_skip_count` per `(hostel, meal_date, meal_slot)` using menu content, historical skip patterns, day-of-week, and campus calendar context (exams, holidays, fests), outputting explainable feature contributions.
4. **Predictive Pooled Backup-Meal Batching**:
   - Auto-open or manually launch backup meal batches ahead of peak ordering time (`opens_at` to `cutoff_at`).
   - Group orders by `(hostel_id, restaurant_id, meal_date, meal_slot)`.
   - Compute dynamic tiered delivery fees per order based on live participant count; lock final fee at cutoff/settlement.
   - Track full batch lifecycle: `predicted` -> `open` -> `locked` -> `confirmed` -> `preparing` -> `out_for_delivery` -> `delivered` (or `cancelled`).
5. **AI Food Recommendation Assistant**: Context-grounded assistant recommending open pooled batches and dishes aligned with student dietary rules, budget, and cutoff deadlines.
6. **Swiggy Operational Analytics**: Track order consolidation ratios, fee savings, prediction accuracy (MAE/calibration), restaurant SLA timelines, and hostel-restaurant geo-corridors.

### 1.3 User Roles & RBAC Matrix
| Capability | Student | Hostel Rep | Restaurant Partner | Ops Admin |
|---|---|---|---|---|
| View verified mess menus & skip-risk alerts | Yes (own hostel) | Yes (own hostel) | No | Yes (all) |
| Upload/verify mess menus & campus events | No | Yes (own hostel/campus) | No | Yes |
| View & join open pooled batches | Yes (own hostel) | Yes (own hostel) | View assigned | Yes (all) |
| Manage restaurant menu catalog | No | No | Yes (own restaurant) | Yes |
| Transition batch fulfillment status | No | No | Yes (`confirmed` -> `delivered`) | Yes (all) |
| Configure fee tiers & skip thresholds | No | No | No | Yes |
| Use AI Food Recommendation Assistant | Yes | Yes | No | Yes |
| View Swiggy Operational Analytics | Personal savings | Hostel summary | Partner summary | Full platform |

---

## 2. System Architecture

```mermaid
flowchart LR
    Client["React 18 + Vite SPA (Lazy Routes + Tailwind + Recharts)"]
    SupaAuth["Supabase Auth (JWT + GoTrue)"]
    API["FastAPI Backend (Rate Limit, Security Headers, JSON Logging)"]
    DB["PostgreSQL 15+ (Supabase RLS + AsyncPG Pool + Row Locks)"]
    ML["Skip-Risk ML Pipeline (scikit-learn)"]
    Vision["Gemini Vision Menu Extractor (Server-Only)"]
    SwiggyMCP["Swiggy MCP / Mock Adapter (mcp.swiggy.com/food)"]

    Client -->|"HTTPS Bearer JWT / Auth WS"| API
    Client -->|"Anon Key PKCE Sign-In"| SupaAuth
    API -->|"Verify JWT"| SupaAuth
    API -->|"Async SQLAlchemy + Row Locks"| DB
    API -->|"Inference & Re-train"| ML
    API -->|"Magic-Byte Validated Upload"| Vision
    API -->|"Streamable HTTP JSON-RPC 2.0"| SwiggyMCP
```

### Key Architectural Decisions
- **Single Source of Truth for Schema**: Alembic migrations inside `backend/alembic/versions/` manage all PostgreSQL tables, enums, constraints, and indexes.
- **Transactional Concurrency**: Joining/leaving a pooled batch acquires a PostgreSQL row lock (`SELECT ... FOR UPDATE`) on `meal_batches` so `current_order_count`, capacity checks, and `current_fee_per_order` remain atomic under concurrent student checkouts.
- **Strict Grounding for AI**:
  - Menu extraction outputs strict JSON validated by Pydantic and enters `extracted` status—never auto-published without Hostel Rep review.
  - The Food Assistant retrieves live `open` batches and available `restaurant_menu_items` from PostgreSQL first, constraining LLM responses to verified IDs and prices.

---

## 3. Database Schema (PostgreSQL)

### Core Tables
1. **`campuses`**: `id (UUID PK)`, `name`, `city`, `latitude`, `longitude`, `timezone`, `created_at`
2. **`hostels`**: `id (UUID PK)`, `campus_id (FK)`, `name`, `code`, `student_capacity`, `latitude`, `longitude`, `mess_timings (JSONB)`, `is_demo (BOOL)`, `created_at`
3. **`users`**: `id (UUID PK = Supabase auth.users.id)`, `email (UNIQUE)`, `full_name`, `role (user_role ENUM)`, `hostel_id (FK nullable)`, `restaurant_id (FK nullable)`, `dietary_preferences (JSONB)`, `is_active (BOOL)`, `created_at`
4. **`restaurants`**: `id (UUID PK)`, `campus_id (FK)`, `name`, `cuisine_types (TEXT[])`, `latitude`, `longitude`, `avg_prep_mins`, `min_batch_size`, `max_batch_capacity`, `base_solo_delivery_fee (NUMERIC)`, `is_active (BOOL)`, `is_demo (BOOL)`, `created_at`
5. **`restaurant_menu_items`**: `id (UUID PK)`, `restaurant_id (FK)`, `name`, `description`, `category`, `price (NUMERIC)`, `is_veg (BOOL)`, `tags (TEXT[])`, `prep_time_mins`, `is_available (BOOL)`, `is_demo (BOOL)`
6. **`mess_menus`**: `id (UUID PK)`, `hostel_id (FK)`, `week_start_date (DATE)`, `source_file_url`, `extraction_status (extracted|verified|failed)`, `ai_raw_response (JSONB)`, `verified_by (FK users)`, `verified_at`, `is_demo (BOOL)`, `created_at`
7. **`mess_menu_items`**: `id (UUID PK)`, `mess_menu_id (FK)`, `meal_date (DATE)`, `meal_slot (meal_slot ENUM)`, `dishes (JSONB)`, `cuisine_tags (TEXT[])`, `veg_only (BOOL)`, `ai_confidence (FLOAT)`, `is_edited (BOOL)`
8. **`campus_calendar_events`**: `id (UUID PK)`, `campus_id (FK)`, `event_date (DATE)`, `event_type (exam|holiday|fest|normal)`, `title`, `impact_weight (FLOAT)`
9. **`skip_predictions`**: `id (UUID PK)`, `hostel_id (FK)`, `mess_menu_item_id (FK nullable)`, `meal_date (DATE)`, `meal_slot (meal_slot ENUM)`, `skip_probability (FLOAT)`, `predicted_skip_count (INT)`, `feature_contributions (JSONB)`, `model_version (TEXT)`, `actual_skip_count (INT nullable)`, `created_at`
10. **`delivery_fee_tiers`**: `id (UUID PK)`, `campus_id (FK nullable)`, `name`, `tiers (JSONB)`, `is_default (BOOL)`, `created_at`
11. **`meal_batches`**: `id (UUID PK)`, `hostel_id (FK)`, `restaurant_id (FK)`, `skip_prediction_id (FK nullable)`, `fee_tier_id (FK)`, `meal_date (DATE)`, `meal_slot (meal_slot ENUM)`, `status (batch_status ENUM)`, `opens_at`, `cutoff_at`, `estimated_delivery_at`, `min_orders_required`, `max_orders_capacity`, `current_order_count`, `current_fee_per_order`, `trigger_source (auto_prediction|hostel_rep|ops_admin)`, `is_demo (BOOL)`, `created_at`, `updated_at`
12. **`orders`**: `id (UUID PK)`, `batch_id (FK)`, `student_id (FK)`, `status (order_status ENUM)`, `subtotal_amount`, `locked_delivery_fee`, `estimated_solo_fee`, `fee_savings`, `special_instructions`, `created_at`, `updated_at`
13. **`order_items`**: `id (UUID PK)`, `order_id (FK)`, `menu_item_id (FK)`, `quantity`, `unit_price`
14. **`batch_status_events`**: `id (UUID PK)`, `batch_id (FK)`, `from_status`, `to_status`, `changed_by (FK nullable)`, `reason`, `created_at`
15. **`historical_meal_outcomes`**: `id (UUID PK)`, `hostel_id (FK)`, `meal_date`, `meal_slot`, `dish_names (TEXT[])`, `total_students`, `actual_skips`, `event_type`, `is_demo (BOOL)`, `created_at`
16. **`assistant_messages`**: `id (UUID PK)`, `user_id (FK)`, `hostel_id (FK nullable)`, `role (user|assistant)`, `content`, `recommended_batch_ids (UUID[])`, `created_at`

### Key Constraints & Indexes
- Partial unique index on `meal_batches (hostel_id, restaurant_id, meal_date, meal_slot)` WHERE `status != 'cancelled'`.
- Composite index on `skip_predictions (hostel_id, meal_date, meal_slot)`.
- Composite index on `orders (student_id, created_at DESC)` and `orders (batch_id, status)`.

---

## 4. API Structure (`/api/v1`)

All endpoints return JSON. Protected endpoints require `Authorization: Bearer <supabase_jwt>`.

- **System**: `GET /health`
- **Auth & Users**:
  - `GET /auth/me`
  - `PATCH /auth/me/preferences`
- **Campuses, Hostels & Events**:
  - `GET /campuses`, `GET /hostels`
  - `GET /calendar-events`, `POST /calendar-events`
- **Mess Menus & Vision AI**:
  - `POST /menus/extract` (multipart image/PDF -> Vision LLM -> draft menu)
  - `GET /menus`
  - `PUT /menus/{menu_id}/verify`
- **Skip-Risk ML**:
  - `POST /predictions/run`
  - `GET /predictions`
  - `POST /predictions/{prediction_id}/feedback`
- **Pooled Meal Batches**:
  - `GET /batches`, `GET /batches/{batch_id}`
  - `POST /batches`
  - `POST /batches/auto-open`
  - `PATCH /batches/{batch_id}/status`
- **Orders**:
  - `POST /orders`
  - `GET /orders/my`
  - `POST /orders/{order_id}/cancel`
- **Restaurants**:
  - `GET /restaurants`, `GET /restaurants/{restaurant_id}/menu`
  - `POST /restaurants/{restaurant_id}/menu`, `PATCH /restaurants/{restaurant_id}/menu/{item_id}`
- **AI Food Assistant**:
  - `POST /assistant/recommend`
- **Operational Analytics**:
  - `GET /analytics/overview`
  - `GET /analytics/savings-timeseries`
  - `GET /analytics/prediction-accuracy`
  - `GET /analytics/geo-corridors`

---

## 5. Module-Wise Development Roadmap
- **Module 0 (Current)**: Architecture, DB schema, API design, folder structure, environment templates, README.
- **Module 1 — Backend Core, DB & Auth/RBAC**: FastAPI app skeleton, config, async SQLAlchemy + Alembic initial migration, Supabase JWT verification, RBAC dependencies, `/health`, `/auth/me`, and demo seed CLI.
- **Module 2 — Frontend Foundation & Role Shell**: Vite + React + TypeScript + Tailwind setup, Supabase Auth UI, protected role-based navigation shell, shared API client & error/loading primitives.
- **Module 3 — Campus/Hostel & AI Vision Menu Pipeline**: Hostel/restaurant CRUD, Vision LLM menu extraction endpoint + Hostel Rep human-in-the-loop verification screen.
- **Module 4 — ML Skip-Risk Prediction Engine**: Feature engineering, synthetic-plus-historical training pipeline, calibrated model inference, feature importance UI, actual-skip feedback loop.
- **Module 5 — Pooled Batching & Dynamic Fee Engine**: Auto-open scheduler/trigger, transactional order placement & cancellation, live fee-tier progress UI, Restaurant Partner fulfillment workflow.
- **Module 6 — Grounded AI Food Recommendation Assistant**: Retrieval-augmented recommendation endpoint + interactive student assistant drawer/page.
- **Module 7 — Swiggy Operational Analytics & Geo-Corridors**: Recharts dashboards (fee savings, order consolidation, ML calibration) + Leaflet hostel-restaurant corridor map.
- **Module 8 — Hardening, Automated Tests & Deployment**: End-to-end tests, rate limiting, production Vercel/FastAPI deployment configs, final README verification.

---

## 6. Dependencies & Integration Risks
1. **Vision LLM Output Variance**: Handwritten or skewed mess menu photos can produce malformed JSON or misread meal slots. *Mitigation*: Enforce strict schema validation, per-item confidence scores, and mandatory Hostel Rep verification before publishing.
2. **ML Cold Start**: New hostels lack historical skip records. *Mitigation*: Train baseline model on curated realistic demo seed dataset + dish-category priors, clearly flag prediction confidence, and calibrate as `actual_skip_count` feedback arrives.
3. **Batch Checkout Concurrency**: Simultaneous orders near `max_orders_capacity` or `cutoff_at` could cause overselling or stale fee tiers. *Mitigation*: PostgreSQL `SELECT ... FOR UPDATE` row locks around order creation/cancellation.
4. **Python 3.13 Compatibility**: Some compiled ML packages lag behind brand-new Python minor releases. *Mitigation*: Pin tested versions (`scikit-learn`, `numpy`, `pydantic`, `fastapi`) or target Python 3.12 in container/hosting runtime while verifying locally on Python 3.13.
5. **Auth Sync (Supabase Auth vs. App `users` Table)**: A user signing up via Supabase Auth must have a matching internal `users` row and verified role. *Mitigation*: Auto-provision `student` profile on first authenticated `/auth/me` call, and restrict elevated roles (`hostel_rep`, `restaurant_partner`, `ops_admin`) to admin assignment or DB seed.
6. **API Key Leakage**: Exposing Gemini/OpenAI or Supabase service keys in `VITE_*` variables. *Mitigation*: Keep all AI calls and admin DB access strictly inside FastAPI.
