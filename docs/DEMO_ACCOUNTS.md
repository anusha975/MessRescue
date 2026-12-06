# Mess Rescue — Demo Accounts & Login Instructions

## 1. Local Demo Sandbox Mode (Zero External Auth Setup)
When running the frontend locally without live Supabase credentials configured in `frontend/.env`, [`AuthContext.tsx`](../frontend/src/app/AuthContext.tsx) enables **1-Click Demo Sandbox Sign-In** on `/login` for all four RBAC personas:

| Role | Email | Default Redirect Route | Assigned Scope |
| --- | --- | --- | --- |
| **Student** | `student@messrescue.demo` | `/student` | Nilgiri Hostel (`NLG-AB`), Room `B-214` |
| **Hostel Representative** | `rep@messrescue.demo` | `/hostel-rep` | Nilgiri Hostel (`NLG-AB`), Room `A-101` |
| **Restaurant Partner** | `partner@messrescue.demo` | `/restaurant-dashboard` | Deccan Handi & Biryani |
| **Swiggy Operations Admin** | `admin@messrescue.demo` | `/ops-dashboard` | Global Platform / All Hostels |

> **Demo Banner Notice**: Demo sandbox logins are clearly marked `authMode: "demo_sandbox"`. Demo seed records in PostgreSQL are tagged `is_demo = TRUE` and can be seeded via `POST /api/v1/analytics/seed-demo` (`ops_admin`).

---

## 2. Live Supabase Authentication Mode
When connected to a real Supabase project:
1. Run `supabase/migrations/001`–`010` and `supabase/seed/001_demo_auth_seed.sql`.
2. **Student Registration**: Navigate to `/register`, choose a campus hostel from `GET /api/v1/auth/hostels`, enter room number and password, and sign up (`POST /api/v1/auth/register`).
3. **Role Promotion for Demo Accounts** (per `supabase/seed/001_demo_auth_seed.sql`):
   - Create users for `student@messrescue.demo`, `rep@messrescue.demo`, `partner@messrescue.demo`, and `admin@messrescue.demo` in Supabase Auth.
   - Assign elevated roles (`hostel_rep`, `restaurant_partner`, `ops_admin`) in `public.users` and `public.user_roles`.
4. **Password Reset Flow**:
   - Visit `/login` -> click **Forgot Password** -> `/reset-password` -> `POST /api/v1/auth/reset-password` triggers Supabase password recovery.

---

## 3. Swiggy MCP Mock vs. Live Mode
- By default (`SWIGGY_MCP_MODE=auto` with empty `SWIGGY_MCP_OAUTH_TOKEN`), all `/api/v1/mcp/*` endpoints run through `MockSwiggyMcpAdapter` (`is_mock: true`, `provider: "mock_swiggy_mcp_adapter"`).
- No real Swiggy orders or real payments are ever submitted without a valid user OAuth 2.1 Bearer token.
