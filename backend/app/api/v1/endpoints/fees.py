from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuthenticatedContext, require_roles
from app.db.session import get_db
from app.models.fee_models import FeePolicyRecord
from app.schemas.fee_schemas import (
    FeeCalculationRequest,
    FeeCalculationResponse,
    FeePolicyInput,
    FeePolicyOut,
)
from app.services.fee_engine import calculate_dynamic_delivery_fee, resolve_fee_policy

router = APIRouter(prefix="/fees", tags=["Dynamic Delivery Fee Engine"])


@router.get("/policies", response_model=List[FeePolicyOut])
async def list_fee_policies(
    _ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
) -> List[FeePolicyRecord]:
    res = await db.execute(select(FeePolicyRecord).order_by(FeePolicyRecord.is_default.desc()))
    return list(res.scalars().all())


@router.post("/policies", response_model=FeePolicyOut, status_code=status.HTTP_201_CREATED)
async def create_fee_policy(
    payload: FeePolicyInput,
    _ctx: AuthenticatedContext = Depends(require_roles("ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> FeePolicyRecord:
    policy = FeePolicyRecord(**payload.model_dump())
    db.add(policy)
    await db.commit()
    await db.refresh(policy)
    return policy


@router.post("/calculate", response_model=FeeCalculationResponse)
async def calculate_fee_breakdown(
    payload: FeeCalculationRequest,
    _ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
) -> FeeCalculationResponse:
    """Compute transparent live delivery fee breakdown from configured policy + batch state."""
    policy = await resolve_fee_policy(
        db=db,
        restaurant_id=payload.restaurant_id,
        hostel_id=payload.hostel_id,
        delivery_slot=payload.delivery_slot,
    )
    return calculate_dynamic_delivery_fee(payload, policy)
