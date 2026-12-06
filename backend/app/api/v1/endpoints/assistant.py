from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import (
    AuthenticatedContext,
    assert_hostel_access,
    require_roles,
)
from app.db.session import get_db
from app.models.assistant_models import AssistantMessageRecord
from app.schemas.assistant_schemas import (
    AssistantHistoryItem,
    AssistantRecommendRequest,
    AssistantRecommendResponse,
)
from app.services.food_assistant import FoodAssistantService

router = APIRouter(prefix="/assistant", tags=["AI Food Recommendation Assistant"])


def get_assistant_service(settings: Settings = Depends(get_settings)) -> FoodAssistantService:
    return FoodAssistantService(settings=settings)


@router.post("/recommend", response_model=AssistantRecommendResponse)
async def recommend_food(
    payload: AssistantRecommendRequest,
    ctx: AuthenticatedContext = Depends(require_roles("student", "hostel_rep", "ops_admin")),
    db: AsyncSession = Depends(get_db),
    assistant: FoodAssistantService = Depends(get_assistant_service),
) -> AssistantRecommendResponse:
    target_hostel_id = payload.hostel_id or ctx.hostel_id
    if not target_hostel_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="hostel_id is required to match open hostel pools.",
        )
    if ctx.role != "ops_admin":
        assert_hostel_access(ctx, target_hostel_id)

    return await assistant.recommend(
        db=db,
        user_id=ctx.user.id,
        hostel_id=target_hostel_id,
        query=payload.query,
        limit=payload.limit,
    )


@router.get("/history", response_model=List[AssistantHistoryItem])
async def get_assistant_history(
    limit: int = Query(default=20, ge=1, le=50),
    ctx: AuthenticatedContext = Depends(require_roles("student", "hostel_rep", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> List[AssistantHistoryItem]:
    rows = (
        await db.execute(
            select(AssistantMessageRecord)
            .where(AssistantMessageRecord.user_id == ctx.user.id)
            .order_by(AssistantMessageRecord.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [
        AssistantHistoryItem(
            id=r.id,
            query_text=r.query_text,
            extracted_constraints=dict(r.extracted_constraints or {}),
            recommended_dish_ids=list(r.recommended_dish_ids or []),
            parser_source=r.parser_source,
            fallback_used=r.fallback_used,
            created_at=r.created_at,
        )
        for r in rows
    ]
