from dataclasses import dataclass
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.fee_models import FeePolicyRecord
from app.schemas.fee_schemas import (
    FeeCalculationRequest,
    FeeCalculationResponse,
    FeeComparisonOut,
    MinimumGuaranteeMode,
    SubscriptionStatus,
)


@dataclass
class ResolvedFeeConfig:
    policy_name: str
    solo_delivery_cost: float
    total_batch_rider_cost: float
    min_guaranteed_batch_size: int
    swiggy_promo_subsidy_per_order: float
    pro_pass_free_threshold: int
    pro_pass_fee_cap: float
    semester_pass_free_threshold: int
    semester_pass_fee_cap: float
    minimum_guarantee_mode: MinimumGuaranteeMode
    is_demo_assumption: bool


DEFAULT_FALLBACK_POLICY = ResolvedFeeConfig(
    policy_name="Default Configurable Campus Policy",
    solo_delivery_cost=35.0,
    total_batch_rider_cost=100.0,
    min_guaranteed_batch_size=5,
    swiggy_promo_subsidy_per_order=0.0,
    pro_pass_free_threshold=10,
    pro_pass_fee_cap=9.0,
    semester_pass_free_threshold=5,
    semester_pass_fee_cap=5.0,
    minimum_guarantee_mode="fallback_to_solo_on_failure",
    is_demo_assumption=True,
)


async def resolve_fee_policy(
    db: Optional[AsyncSession],
    restaurant_id: Optional[str] = None,
    hostel_id: Optional[str] = None,
    delivery_slot: Optional[str] = None,
) -> ResolvedFeeConfig:
    """Resolve the most specific configured fee policy (restaurant/hostel/slot -> default)."""
    if db is None:
        return DEFAULT_FALLBACK_POLICY

    policies = list((await db.execute(select(FeePolicyRecord))).scalars().all())
    if not policies:
        return DEFAULT_FALLBACK_POLICY

    def score(p: FeePolicyRecord) -> int:
        if p.restaurant_id and p.restaurant_id != restaurant_id:
            return -1
        if p.hostel_id and p.hostel_id != hostel_id:
            return -1
        if p.delivery_slot and p.delivery_slot != delivery_slot:
            return -1
        pts = 0
        if p.restaurant_id == restaurant_id and restaurant_id:
            pts += 4
        if p.hostel_id == hostel_id and hostel_id:
            pts += 2
        if p.delivery_slot == delivery_slot and delivery_slot:
            pts += 1
        if p.is_default:
            pts += 0
        return pts

    ranked = [(score(p), p) for p in policies if score(p) >= 0]
    if not ranked:
        return DEFAULT_FALLBACK_POLICY

    ranked.sort(key=lambda pair: (pair[0], pair[1].is_default), reverse=True)
    best = ranked[0][1]

    return ResolvedFeeConfig(
        policy_name=best.name,
        solo_delivery_cost=best.solo_delivery_cost,
        total_batch_rider_cost=best.total_batch_rider_cost,
        min_guaranteed_batch_size=best.min_guaranteed_batch_size,
        swiggy_promo_subsidy_per_order=best.swiggy_promo_subsidy_per_order,
        pro_pass_free_threshold=best.pro_pass_free_threshold,
        pro_pass_fee_cap=best.pro_pass_fee_cap,
        semester_pass_free_threshold=best.semester_pass_free_threshold,
        semester_pass_fee_cap=best.semester_pass_fee_cap,
        minimum_guarantee_mode=best.minimum_guarantee_mode,  # type: ignore[arg-type]
        is_demo_assumption=best.is_demo_assumption,
    )


def calculate_dynamic_delivery_fee(
    req: FeeCalculationRequest,
    config: ResolvedFeeConfig,
) -> FeeCalculationResponse:
    """
    Pure, deterministic fee calculation supporting:
    - Cost splitting across confirmed orders
    - Configurable promotional Swiggy subsidy
    - Subscription pass discounts (free, pro_pass, semester_pass)
    - Minimum-guarantee shortfall protection
    - Batch failure fallback to solo delivery
    """
    solo_cost = req.solo_delivery_cost if req.solo_delivery_cost is not None else config.solo_delivery_cost
    total_batch_cost = (
        req.total_delivery_cost
        if req.total_delivery_cost is not None
        else config.total_batch_rider_cost
    )
    min_guarantee = (
        req.min_guaranteed_batch_size
        if req.min_guaranteed_batch_size is not None
        else config.min_guaranteed_batch_size
    )
    promo_subsidy = (
        req.swiggy_promo_subsidy_per_order
        if req.swiggy_promo_subsidy_per_order is not None
        else config.swiggy_promo_subsidy_per_order
    )
    guarantee_mode: MinimumGuaranteeMode = (
        req.minimum_guarantee_mode or config.minimum_guarantee_mode
    )

    confirmed = max(0, req.confirmed_orders)

    # Batch Failure Fallback: batch did not meet threshold at cutoff -> solo regular delivery
    if req.batch_failed_fallback:
        per_order_cost = round(solo_cost, 2)
        student_fee = round(solo_cost, 2)
        total_cost = round(solo_cost * max(1, confirmed), 2)
        return FeeCalculationResponse(
            policy_name=config.policy_name,
            confirmed_orders=confirmed,
            effective_orders_divisor=max(1, confirmed),
            total_delivery_cost=total_cost,
            delivery_cost_per_order=per_order_cost,
            student_delivery_fee=student_fee,
            swiggy_subsidy=0.0,
            pass_discount=0.0,
            savings_per_student=0.0,
            platform_contribution=0.0,
            batch_total_platform_contribution=0.0,
            minimum_guarantee_applied=False,
            batch_failed_fallback=True,
            subscription_status=req.subscription_status,
            comparison=FeeComparisonOut(
                solo_delivery=solo_cost,
                pooled_delivery=student_fee,
                potential_saving=0.0,
                disclaimer="Batch failed minimum guarantee; regular delivery fee applied (demo assumptions).",
            ),
            is_demo_assumption=config.is_demo_assumption,
        )

    effective_orders = max(1, confirmed)
    min_guarantee_applied = False
    guarantee_shortfall_per_order = 0.0

    if confirmed < min_guarantee and guarantee_mode == "platform_absorbs_shortfall":
        # Protect student fee using min_guaranteed_batch_size as divisor; platform absorbs shortfall
        min_guarantee_applied = True
        divisor = min_guarantee
        raw_cost_per_order = round(total_batch_cost / divisor, 2)
        if confirmed > 0:
            actual_rider_share = total_batch_cost / confirmed
            guarantee_shortfall_per_order = max(0.0, actual_rider_share - raw_cost_per_order)
    else:
        divisor = effective_orders
        raw_cost_per_order = round(total_batch_cost / divisor, 2)

    # Clamp base cost before subsidy to solo_cost so pooling never costs more than solo delivery
    capped_cost_per_order = min(solo_cost, raw_cost_per_order)
    promo_applied = min(capped_cost_per_order, promo_subsidy)
    fee_after_promo = max(0.0, capped_cost_per_order - promo_applied)

    # Subscription pass discounts
    pass_discount = 0.0
    sub: SubscriptionStatus = req.subscription_status
    if sub == "pro_pass":
        if confirmed >= config.pro_pass_free_threshold:
            pass_discount = fee_after_promo
        elif fee_after_promo > config.pro_pass_fee_cap:
            pass_discount = fee_after_promo - config.pro_pass_fee_cap
    elif sub == "semester_pass":
        if confirmed >= config.semester_pass_free_threshold:
            pass_discount = fee_after_promo
        elif fee_after_promo > config.semester_pass_fee_cap:
            pass_discount = fee_after_promo - config.semester_pass_fee_cap

    pass_discount = round(max(0.0, pass_discount), 2)
    student_fee = round(max(0.0, fee_after_promo - pass_discount), 2)
    savings_per_student = round(max(0.0, solo_cost - student_fee), 2)

    swiggy_subsidy = round(promo_applied + guarantee_shortfall_per_order, 2)
    platform_contribution_per_order = round(swiggy_subsidy + pass_discount, 2)
    batch_total_platform_contribution = round(
        max(0.0, total_batch_cost - (student_fee * confirmed))
        if confirmed > 0
        else platform_contribution_per_order,
        2,
    )

    return FeeCalculationResponse(
        policy_name=config.policy_name,
        confirmed_orders=confirmed,
        effective_orders_divisor=divisor,
        total_delivery_cost=round(total_batch_cost, 2),
        delivery_cost_per_order=round(raw_cost_per_order, 2),
        student_delivery_fee=student_fee,
        swiggy_subsidy=swiggy_subsidy,
        pass_discount=pass_discount,
        savings_per_student=savings_per_student,
        platform_contribution=platform_contribution_per_order,
        batch_total_platform_contribution=batch_total_platform_contribution,
        minimum_guarantee_applied=min_guarantee_applied,
        batch_failed_fallback=False,
        subscription_status=sub,
        comparison=FeeComparisonOut(
            solo_delivery=round(solo_cost, 2),
            pooled_delivery=student_fee,
            potential_saving=savings_per_student,
            disclaimer="Calculated using configurable demo fee assumptions, not actual Swiggy commercial prices.",
        ),
        is_demo_assumption=config.is_demo_assumption,
    )
