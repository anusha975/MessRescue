# Mess Rescue — Production Deployment Guide

## 1. Environment Configuration

### Backend (`backend/.env`)
Copy [`backend/.env.example`](../backend/.env.example) to `backend/.env` and set production secrets (never commit `.env`):
```env
APP_NAME=Mess Rescue API
APP_ENV=production
DEBUG=false
API_V1_PREFIX=/api/v1
CORS_ORIGINS=https://your-frontend.vercel.app

DATABASE_URL=postgresql+asyncpg://postgres:<password>@<db-host>:5432/postgres

SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_ANON_KEY=<supabase-anon-key>
SUPABASE_JWT_SECRET=<supabase-jwt-secret>
SUPABASE_SERVICE_ROLE_KEY=<supabase-service-role-key>

LLM_PROVIDER=gemini
GEMINI_API_KEY=<server-only-gemini-key>
GEMINI_VISION_MODEL=gemini-2.5-flash
GEMINI_CHAT_MODEL=gemini-2.5-flash

SWIGGY_MCP_MODE=auto
SWIGGY_MCP_FOOD_URL=https://mcp.swiggy.com/food
SWIGGY_MCP_DINEOUT_URL=https://mcp.swiggy.com/dineout
SWIGGY_MCP_OAUTH_TOKEN=

RATE_LIMIT_ENABLED=true
RATE_LIMIT_PER_MINUTE=180
RATE_LIMIT_SENSITIVE_PER_MINUTE=30
```

### Frontend (`frontend/.env`)
Copy [`frontend/.env.example`](../frontend/.env.example) to `frontend/.env`:
```env
VITE_API_BASE_URL=https://api.your-domain.com/api/v1
VITE_SUPABASE_URL=https://<project-ref>.supabase.co
VITE_SUPABASE_ANON_KEY=<supabase-anon-key>
VITE_ENABLE_DEMO_BANNER=false
```
> Keep `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `DATABASE_URL`, `GEMINI_API_KEY`, and `SWIGGY_MCP_OAUTH_TOKEN` strictly on the backend.

---

## 2. PostgreSQL Setup & Production Migrations

1. Provision PostgreSQL 15+ (or a Supabase project).
2. Execute SQL migrations `001` through `010` sequentially using [`supabase/apply_migrations.sh`](../supabase/apply_migrations.sh) or the Supabase SQL Editor:
   ```bash
   export DATABASE_URL="postgresql://postgres:<password>@<host>:5432/postgres"
   bash supabase/apply_migrations.sh
   ```
3. Optional prototype seed (tagged `is_demo = TRUE`):
   ```bash
   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/seed/001_demo_auth_seed.sql
   ```

---

## 3. FastAPI Backend Deployment (Docker / Render / Fly.io)

[`backend/Dockerfile`](../backend/Dockerfile) and [`backend/Procfile`](../backend/Procfile) run multi-worker Uvicorn on port `8000`:
```bash
cd backend
docker build -t mess-rescue-api .
docker run -d -p 8000:8000 --env-file .env mess-rescue-api
```
- **Render / Railway**: Set Root Directory to `backend`, Start Command `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 2`, Health Check Path `/health/ready`.

---

## 4. Frontend Deployment (Vercel / Docker + Nginx)

### Option A: Vercel
1. Set Root Directory to `frontend`.
2. Build Command: `npm run build` | Output Directory: `dist`.
3. Add `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, and `VITE_SUPABASE_ANON_KEY` in Vercel Environment Variables.
4. [`frontend/vercel.json`](../frontend/vercel.json) handles SPA client-side routing (`/* -> /index.html`), long-lived immutable asset caching, and security headers.

### Option B: Docker + Nginx
```bash
cd frontend
docker build --build-arg VITE_API_BASE_URL=https://api.your-domain.com/api/v1 -t mess-rescue-web .
docker run -d -p 80:80 mess-rescue-web
```

---

## 5. Full Local Production Stack (`docker-compose`)
Run PostgreSQL 15 + FastAPI + Nginx SPA together locally:
```bash
docker compose up --build
```
- Frontend: `http://localhost:8080`
- Backend OpenAPI Docs: `http://localhost:8000/docs`

---

## 6. Health & Readiness Verification
- **Liveness**: `GET /health` returns HTTP `200` (`{"status": "ok", "service": "Mess Rescue API", ...}`).
- **Readiness**: `GET /health/ready` runs `SELECT 1` against PostgreSQL, returning HTTP `200` (`{"status": "ready", "database": "connected", "db_latency_ms": ...}`) or HTTP `503` if DB connectivity fails.
