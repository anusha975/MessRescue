from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuthenticatedContext, require_roles
from app.db.session import get_db
from app.models.auth_models import Restaurant
from app.models.retention_models import WeekendDineoutGroupRecord
from app.schemas.retention_schemas import (
    ApplyReferralRequest,
    CreateDineoutGroupRequest,
    DineoutGroupOut,
    FriendBillBreakdown,
    RecordStreakOrderRequest,
    RetentionConfigIn,
    RetentionConfigOut,
    RetentionDashboardOut,
    SubscribePassRequest,
    SubscriptionStatusOut,
)
from app.services import retention_service

router = APIRouter(prefix="/retention", tags=["Mess Rescue Pass & Retention"])


@router.get("/config", response_model=RetentionConfigOut)
async def get_retention_config(
    _ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
) -> RetentionConfigOut:
    cfg = await retention_service.get_or_create_config(db)
    return RetentionConfigOut.model_validate(cfg)


@router.put("/config", response_model=RetentionConfigOut)
async def update_retention_config(
    payload: RetentionConfigIn,
    _ctx: AuthenticatedContext = Depends(require_roles("ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> RetentionConfigOut:
    """Admin-only configuration for pass prices, referral bonuses, streaks, and Dineout discounts."""
    cfg = await retention_service.update_config(db, payload)
    return RetentionConfigOut.model_validate(cfg)


@router.get("/me", response_model=RetentionDashboardOut)
async def get_my_retention_dashboard(
    ctx: AuthenticatedContext = Depends(require_roles("student", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> RetentionDashboardOut:
    return await retention_service.build_retention_dashboard(db, ctx.user)


@router.post("/pass/subscribe", response_model=SubscriptionStatusOut)
async def subscribe_pass(
    payload: SubscribePassRequest,
    ctx: AuthenticatedContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> SubscriptionStatusOut:
    return await retention_service.subscribe_pass(db, ctx.user, payload)


@router.post("/pass/renew", response_model=SubscriptionStatusOut)
async def renew_pass(
    ctx: AuthenticatedContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> SubscriptionStatusOut:
    return await retention_service.renew_pass(db, ctx.user)


@router.post("/pass/cancel", response_model=SubscriptionStatusOut)
async def cancel_pass(
    ctx: AuthenticatedContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> SubscriptionStatusOut:
    return await retention_service.cancel_pass(db, ctx.user)


@router.post("/referrals/apply", response_model=RetentionDashboardOut)
async def apply_referral_code(
    payload: ApplyReferralRequest,
    ctx: AuthenticatedContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> RetentionDashboardOut:
    return await retention_service.apply_referral_code(db, ctx.user, payload.referral_code)


@router.post("/streaks/record", response_model=RetentionDashboardOut)
async def record_streak_order(
    payload: RecordStreakOrderRequest = RecordStreakOrderRequest(),
    ctx: AuthenticatedContext = Depends(require_roles("student", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> RetentionDashboardOut:
    return await retention_service.record_streak_order(db, ctx.user, payload.order_code)


@router.post("/dineout/groups", response_model=DineoutGroupOut)
async def create_dineout_group(
    payload: CreateDineoutGroupRequest,
    ctx: AuthenticatedContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> DineoutGroupOut:
    return await retention_service.create_weekend_dineout_group(db, ctx.user, payload)


@router.get("/dineout/groups", response_model=List[DineoutGroupOut])
async def list_my_dineout_groups(
    ctx: AuthenticatedContext = Depends(require_roles("student", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> List[DineoutGroupOut]:
    cfg = await retention_service.get_or_create_config(db)
    stmt = select(WeekendDineoutGroupRecord).order_by(WeekendDineoutGroupRecord.created_at.desc())
    if ctx.role != "ops_admin":
        stmt = stmt.where(WeekendDineoutGroupRecord.creator_user_id == ctx.user.id)
    groups = (await db.execute(stmt)).scalars().all()

    out: List[DineoutGroupOut] = []
    for g in groups:
        rest_name = (
            await db.execute(select(Restaurant.name).where(Restaurant.id == g.restaurant_id))
        ).scalar_one_or_none() or g.restaurant_id
        group_disc = round(g.estimated_bill * (cfg.dineout_group_discount_pct / 100.0), 2)
        out.append(
            DineoutGroupOut(
                id=g.id,
                restaurant_id=g.restaurant_id,
                restaurant_name=rest_name,
                title=g.title,
                outing_time_label=g.outing_time_label,
                group_size=g.group_size,
                estimated_bill=g.estimated_bill,
                group_discount_amount=group_disc,
                dinecash_applied=g.dinecash_applied,
                net_payable_bill=g.net_payable_bill,
                per_person_cost=g.per_person_cost,
                split_breakdown=[FriendBillBreakdown.model_validate(f) for f in (g.friends or [])],
                invite_code=g.invite_code,
                invite_share_text=f"Weekend Dineout at {rest_name} ({g.outing_time_label}) · Invite {g.invite_code}",
                status=g.status,
                created_at=g.created_at,
            )
        )
    return out
