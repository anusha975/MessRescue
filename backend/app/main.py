import time
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.analytics import router as analytics_router
from app.api.v1.endpoints.assistant import router as assistant_router
from app.api.v1.endpoints.batches import router as batches_router
from app.api.v1.endpoints.fees import router as fees_router
from app.api.v1.endpoints.orders import router as orders_router
from app.api.v1.endpoints.predictions import router as predictions_router
from app.api.v1.endpoints.retention import router as retention_router
from app.api.v1.endpoints.swiggy_mcp import router as swiggy_mcp_router
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.observability import SecurityAndObservabilityMiddleware, register_exception_handlers
from app.core.rate_limit import RateLimitMiddleware
from app.db.session import get_db

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Swiggy-OAuth-Token"],
)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityAndObservabilityMiddleware)
register_exception_handlers(app)


@app.get("/", tags=["System"])
def root_info() -> dict:
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "docs": "/docs",
        "health": "/health",
        "readiness": "/health/ready",
        "api_prefix": settings.API_V1_PREFIX,
    }


@app.get("/health", tags=["System"])
def health_check() -> dict:
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "env": settings.APP_ENV,
        "supabase_configured": settings.supabase_configured,
    }


@app.get("/health/ready", tags=["System"])
async def readiness_check(db: AsyncSession = Depends(get_db)):
    started = time.perf_counter()
    try:
        await db.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return {
            "status": "ready",
            "database": "connected",
            "db_latency_ms": latency_ms,
        }
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "unreachable"},
        )


app.include_router(api_router, prefix=settings.API_V1_PREFIX)
app.include_router(swiggy_mcp_router, prefix="/api")
# Also expose /api/predictions/* and /api/batches/* directly as specified
app.include_router(predictions_router, prefix="/api")
app.include_router(batches_router, prefix="/api")
app.include_router(fees_router, prefix="/api")
app.include_router(assistant_router, prefix="/api")
app.include_router(orders_router, prefix="/api")
app.include_router(retention_router, prefix="/api")
app.include_router(analytics_router, prefix="/api")
