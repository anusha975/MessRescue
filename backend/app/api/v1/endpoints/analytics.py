from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuthenticatedContext, require_roles
from app.db.demo_analytics_seed import seed_demo_analytics_records
from app.db.session import get_db
from app.schemas.analytics_schemas import OpsDashboardResponse
from app.services.analytics_service import build_ops_csv_report, compute_ops_dashboard

router = APIRouter(prefix="/analytics", tags=["Swiggy Operations Analytics"])


@router.get("/ops-dashboard", response_model=OpsDashboardResponse)
async def get_ops_dashboard(
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    hostel_id: Optional[str] = Query(default=None),
    restaurant_id: Optional[str] = Query(default=None),
    _ctx: AuthenticatedContext = Depends(require_roles("ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> OpsDashboardResponse:
    """Return all 6 Swiggy Operations analytics sections aggregated directly from DB records."""
    return await compute_ops_dashboard(
        db=db,
        date_from=date_from,
        date_to=date_to,
        hostel_id=hostel_id,
        restaurant_id=restaurant_id,
    )


@router.get("/export-csv")
async def export_ops_csv(
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    hostel_id: Optional[str] = Query(default=None),
    restaurant_id: Optional[str] = Query(default=None),
    _ctx: AuthenticatedContext = Depends(require_roles("ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Download filtered operations analytics as a CSV report."""
    dashboard = await compute_ops_dashboard(
        db=db,
        date_from=date_from,
        date_to=date_to,
        hostel_id=hostel_id,
        restaurant_id=restaurant_id,
    )
    csv_text = build_ops_csv_report(dashboard)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="mess_rescue_ops_report.csv"'
        },
    )


@router.post("/seed-demo")
async def seed_demo_analytics(
    _ctx: AuthenticatedContext = Depends(require_roles("ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Populate idempotent is_demo=true analytics seed records for local prototype demos."""
    return await seed_demo_analytics_records(db)
