# Mess Rescue — Predictive Pooled Backup-Meal System for Hostel Campuses

Mess Rescue predicts hostel mess meal skips ahead of peak ordering windows, opens pooled backup food batches from nearby partner restaurants, dynamically lowers delivery fees as more students join, provides a grounded AI food recommendation assistant, surfaces Swiggy Operations analytics, and includes a clean Swiggy MCP proxy layer (`mock_swiggy_mcp_adapter` when no live OAuth token is active).

## Production-Hardened Stack
- **Frontend**: React 18 + TypeScript + Tailwind CSS + Recharts + Lucide Icons, built with Vite 6 route-level code splitting (`React.lazy`) and vendor `manualChunks` (`dist` chunks all under 420 kB).
- **Backend**: Python FastAPI + Async SQLAlchemy (`asyncpg` / `aiosqlite`) + Supabase Auth JWT + RBAC + Sliding-Window Rate Limiting + Security Headers + Structured JSON Request Logging.
- **Database**: PostgreSQL 15+ / Supabase with Row Level Security (RLS), transactional row locks (`SELECT ... FOR UPDATE`), per-batch async serialization, and partial unique concurrency constraints across migrations `001`–`010`.
- **AI / ML & Integrations**:
  - Gemini Vision / PDF weekly mess menu extraction with magic-byte upload verification and mandatory Hostel Representative approval before publication.
  - Calibrated scikit-learn Skip-Risk Predictor (Logistic Regression, Random Forest, Gradient Boosting evaluation).
  - Grounded natural-language Food Recommendation Assistant backed strictly by DB menu & open batch state.
  - Swiggy MCP Gateway (`Frontend → FastAPI → SwiggyMcpClient → mcp.swiggy.com/food`) cleanly decoupled from Mess Rescue pooling logic.

## Documentation & Deliverables Index
- **System Architecture Diagram**: [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)
- **Database ER Diagram**: [docs/DATABASE_ER.md](./docs/DATABASE_ER.md)
- **API Reference (118 OpenAPI Operations + WebSockets)**: [docs/API.md](./docs/API.md)
- **Production Deployment Guide**: [docs/DEPLOYMENT.md](./docs/DEPLOYMENT.md)
- **Test Execution Report**: [docs/TEST_REPORT.md](./docs/TEST_REPORT.md)
- **Swiggy MCP Investigation & Integration**: [docs/SWIGGY_MCP_INTEGRATION.md](./docs/SWIGGY_MCP_INTEGRATION.md)
- **Demo Account Instructions**: [docs/DEMO_ACCOUNTS.md](./docs/DEMO_ACCOUNTS.md)
- **Live Demonstration Script**: [docs/DEMO_SCRIPT.md](./docs/DEMO_SCRIPT.md)
- **Innovation Challenge Pitch & Unit Economics**: [docs/HACKATHON_PITCH.md](./docs/HACKATHON_PITCH.md)

## Quick Start (Local Development)

### Backend
```bash
cd backend
cp .env.example .env
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

### Full Verification Commands
```bash
# Backend unit, RBAC, ML, concurrency, security & E2E tests (34 tests)
cd backend && python -m pytest -v

# Frontend TypeScript check & production chunk build
cd frontend && npm run typecheck && npm run build
```

### Full Stack Container Run (`docker-compose`)
```bash
docker compose up --build
```
- Frontend Nginx SPA: `http://localhost:8080`
- FastAPI Backend & Swagger Docs: `http://localhost:8000/docs` (`GET /health/ready` checks PostgreSQL connectivity)
