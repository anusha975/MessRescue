from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import (
    AuthenticatedContext,
    assert_hostel_access,
    require_roles,
)
from app.db.session import get_db
from app.ml.predictor import SkipRiskPredictor, get_skip_predictor
from app.models.prediction_models import SkipPredictionRecord
from app.schemas.prediction_schemas import (
    ModelEvaluationReportOut,
    PredictionHistoryItem,
    RecordActualDemandRequest,
    SkipRiskPredictRequest,
    SkipRiskPredictResponse,
)

router = APIRouter(prefix="/predictions", tags=["ML Skip-Risk Prediction"])


@router.post("/skip-risk", response_model=SkipRiskPredictResponse)
async def predict_skip_risk(
    payload: SkipRiskPredictRequest,
    ctx: AuthenticatedContext = Depends(require_roles("student", "hostel_rep", "ops_admin")),
    db: AsyncSession = Depends(get_db),
    predictor: SkipRiskPredictor = Depends(get_skip_predictor),
) -> SkipRiskPredictResponse:
    """Predict skip probability, risk tier, demand, and batch-opening window and persist history."""
    if ctx.role != "ops_admin" and ctx.hostel_id:
        assert_hostel_access(ctx, payload.hostel_id)

    result = predictor.predict(payload)

    record = SkipPredictionRecord(
        hostel_id=payload.hostel_id,
        meal_label=result["meal"],
        day_of_week=payload.day_of_week,
        meal_slot=payload.meal_type,
        menu_items=payload.menu_items,
        skip_probability=result["skip_probability"],
        risk_level=result["risk_level"],
        predicted_demand=result["predicted_demand"],
        recommended_batch_opening_time=result["recommended_batch_opening_time"],
        recommendation=result["recommendation"],
        model_name=result["model_name"],
        model_version=result["model_version"],
        is_demo_baseline=result["is_demo_baseline"],
        input_features=result["input_features"],
        created_by=ctx.user.id,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    return SkipRiskPredictResponse(
        prediction_id=record.id,
        meal=result["meal"],
        skip_probability=result["skip_probability"],
        risk_level=result["risk_level"],
        predicted_demand=result["predicted_demand"],
        recommended_batch_opening_time=result["recommended_batch_opening_time"],
        recommendation=result["recommendation"],
        model_name=result["model_name"],
        model_version=result["model_version"],
        is_demo_baseline=result["is_demo_baseline"],
        top_factors=result["top_factors"],
    )


@router.get("/history", response_model=List[PredictionHistoryItem])
async def list_prediction_history(
    hostel_id: Optional[str] = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    ctx: AuthenticatedContext = Depends(require_roles("student", "hostel_rep", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> List[PredictionHistoryItem]:
    """Retrieve saved prediction history, clearly separating predicted vs actual observed counts."""
    target_hostel_id = hostel_id or ctx.hostel_id
    stmt = select(SkipPredictionRecord).order_by(SkipPredictionRecord.created_at.desc()).limit(limit)

    if ctx.role != "ops_admin":
        if not target_hostel_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="hostel_id is required.")
        assert_hostel_access(ctx, target_hostel_id)
        stmt = stmt.where(SkipPredictionRecord.hostel_id == target_hostel_id)
    elif hostel_id:
        stmt = stmt.where(SkipPredictionRecord.hostel_id == hostel_id)

    res = await db.execute(stmt)
    rows = res.scalars().all()
    return [
        PredictionHistoryItem(
            id=r.id,
            hostel_id=r.hostel_id,
            meal=r.meal_label,
            day_of_week=r.day_of_week,
            meal_type=r.meal_slot,
            menu_items=list(r.menu_items or []),
            skip_probability=r.skip_probability,
            risk_level=r.risk_level,  # type: ignore[arg-type]
            predicted_demand=r.predicted_demand,
            actual_skip_count=r.actual_skip_count,
            actual_backup_orders=r.actual_backup_orders,
            recommended_batch_opening_time=r.recommended_batch_opening_time,
            recommendation=r.recommendation,
            model_name=r.model_name,
            is_demo_baseline=r.is_demo_baseline,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.patch("/{prediction_id}/actuals", response_model=PredictionHistoryItem)
async def record_actual_demand(
    prediction_id: str,
    payload: RecordActualDemandRequest,
    ctx: AuthenticatedContext = Depends(require_roles("hostel_rep", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> PredictionHistoryItem:
    """Record observed post-meal skips and backup orders for future model calibration."""
    res = await db.execute(
        select(SkipPredictionRecord).where(SkipPredictionRecord.id == prediction_id)
    )
    record = res.scalar_one_or_none()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prediction not found.")
    assert_hostel_access(ctx, record.hostel_id)

    record.actual_skip_count = payload.actual_skip_count
    record.actual_backup_orders = payload.actual_backup_orders
    await db.commit()
    await db.refresh(record)

    return PredictionHistoryItem(
        id=record.id,
        hostel_id=record.hostel_id,
        meal=record.meal_label,
        day_of_week=record.day_of_week,
        meal_type=record.meal_slot,
        menu_items=list(record.menu_items or []),
        skip_probability=record.skip_probability,
        risk_level=record.risk_level,  # type: ignore[arg-type]
        predicted_demand=record.predicted_demand,
        actual_skip_count=record.actual_skip_count,
        actual_backup_orders=record.actual_backup_orders,
        recommended_batch_opening_time=record.recommended_batch_opening_time,
        recommendation=record.recommendation,
        model_name=record.model_name,
        is_demo_baseline=record.is_demo_baseline,
        created_at=record.created_at,
    )


@router.get("/evaluation", response_model=ModelEvaluationReportOut)
async def get_model_evaluation(
    _ctx: AuthenticatedContext = Depends(require_roles("student", "hostel_rep", "ops_admin")),
    predictor: SkipRiskPredictor = Depends(get_skip_predictor),
) -> ModelEvaluationReportOut:
    """Return actual holdout metrics (Precision, Recall, F1, ROC-AUC, Confusion Matrix) for all models."""
    return ModelEvaluationReportOut.model_validate(predictor.get_evaluation_report())


@router.post("/retrain", response_model=ModelEvaluationReportOut)
async def retrain_models(
    _ctx: AuthenticatedContext = Depends(require_roles("ops_admin")),
    predictor: SkipRiskPredictor = Depends(get_skip_predictor),
) -> ModelEvaluationReportOut:
    """Ops Admin triggers chronological re-training & holdout evaluation across LR, RF, and GB."""
    return ModelEvaluationReportOut.model_validate(predictor.retrain())
