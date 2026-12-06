from datetime import datetime, timedelta, timezone
from typing import List, Optional
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth_models import Restaurant, User
from app.models.retention_models import (
    PassSubscriptionRecord,
    RetentionConfigRecord,
    RewardTransactionRecord,
    StudentRetentionProfileRecord,
    WeekendDineoutGroupRecord,
)
from app.schemas.retention_schemas import (
    CreateDineoutGroupRequest,
    DineoutGroupOut,
    FriendBillBreakdown,
    RetentionConfigIn,
    RetentionConfigOut,
    RetentionDashboardOut,
    RewardTransactionOut,
    StudentBundleOut,
    SubscribePassRequest,
    SubscriptionStatusOut,
)
from app.services.batch_service import as_utc
from app.services.payment_sandbox import process_sandbox_payment


async def get_or_create_config(db: AsyncSession) -> RetentionConfigRecord:
    cfg = (
        await db.execute(
            select(RetentionConfigRecord).where(RetentionConfigRecord.is_active.is_(True)).limit(1)
        )
    ).scalar_one_or_none()
    if cfg is None:
        cfg = RetentionConfigRecord(name="Campus Prototype Rewards Policy")
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)
    return cfg


async def update_config(db: AsyncSession, payload: RetentionConfigIn) -> RetentionConfigRecord:
    cfg = await get_or_create_config(db)
    for field, value in payload.model_dump().items():
        setattr(cfg, field, value)
    await db.commit()
    await db.refresh(cfg)
    return cfg


async def get_or_create_profile(db: AsyncSession, user: User) -> StudentRetentionProfileRecord:
    profile = (
        await db.execute(
            select(StudentRetentionProfileRecord).where(
                StudentRetentionProfileRecord.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if profile is None:
        prefix = "".join(c for c in user.full_name.upper() if c.isalpha())[:4] or "STU"
        code = f"RESCUE-{prefix}{uuid.uuid4().hex[:4].upper()}"
        profile = StudentRetentionProfileRecord(
            user_id=user.id,
            referral_code=code,
            dinecash_balance=0.0,
            current_streak=0,
            longest_streak=0,
        )
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    return profile


def compute_subscription_status(
    sub: Optional[PassSubscriptionRecord],
    cfg: RetentionConfigRecord,
) -> SubscriptionStatusOut:
    if sub is None:
        return SubscriptionStatusOut(status="none", discount_eligible=False)

    now = datetime.now(timezone.utc)
    exp = as_utc(sub.expires_at)
    remaining = max(0, (exp - now).days + (1 if (exp - now).total_seconds() > 0 and (exp - now).days == 0 else 0))

    effective_status = sub.status
    if effective_status == "active" and exp <= now:
        effective_status = "expired"

    eligible = effective_status == "active" and exp > now

    return SubscriptionStatusOut(
        subscription_id=sub.id,
        plan_type=sub.plan_type,  # type: ignore[arg-type]
        status=effective_status,  # type: ignore[arg-type]
        auto_renew=sub.auto_renew,
        price_paid=sub.price_paid,
        expires_at=exp,
        days_remaining=remaining if eligible else 0,
        discount_eligible=eligible,
        fee_cap=cfg.pass_fee_cap if eligible else None,
        free_fee_min_orders=cfg.pass_free_fee_min_orders if eligible else None,
        bundle_discount_pct=cfg.student_bundle_discount_pct if eligible else 0.0,
        sandbox_txn_id=sub.sandbox_txn_id,
    )


async def get_latest_subscription(
    db: AsyncSession, user_id: str
) -> Optional[PassSubscriptionRecord]:
    return (
        await db.execute(
            select(PassSubscriptionRecord)
            .where(PassSubscriptionRecord.user_id == user_id)
            .order_by(PassSubscriptionRecord.started_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


def build_student_bundles(cfg: RetentionConfigRecord) -> List[StudentBundleOut]:
    pct = cfg.student_bundle_discount_pct / 100.0
    raw_bundles = [
        ("bnd-biryani", "Midnight Study Biryani Combo", "Deccan Handi & Biryani", ["Chicken/Paneer Dum Biryani", "Raita", "Masala Lemonade"], 265.0, 219.0),
        ("bnd-thali", "Hostel Budget Power Thali", "Dilli Tandoor & Thali Co.", ["Rajma Chawal Bowl", "2 Rotis", "Boondi Raita"], 185.0, 149.0),
        ("bnd-protein", "Gym Macro Recovery Box", "BowlCraft Macro Kitchen", ["Grilled Chicken/Paneer Quinoa Bowl", "Oats Protein Shake"], 340.0, 279.0),
    ]
    out: List[StudentBundleOut] = []
    for bid, title, rest, items, reg_price, stu_price in raw_bundles:
        pass_price = round(stu_price * (1.0 - pct), 2)
        out.append(
            StudentBundleOut(
                id=bid,
                title=title,
                restaurant_name=rest,
                items=items,
                regular_price=reg_price,
                student_bundle_price=stu_price,
                pass_holder_price=pass_price,
                savings=round(reg_price - pass_price, 2),
            )
        )
    return out


async def build_retention_dashboard(db: AsyncSession, user: User) -> RetentionDashboardOut:
    cfg = await get_or_create_config(db)
    profile = await get_or_create_profile(db, user)
    latest_sub = await get_latest_subscription(db, user.id)
    sub_status = compute_subscription_status(latest_sub, cfg)

    tx_rows = (
        await db.execute(
            select(RewardTransactionRecord)
            .where(RewardTransactionRecord.user_id == user.id)
            .order_by(RewardTransactionRecord.created_at.desc())
            .limit(25)
        )
    ).scalars().all()

    return RetentionDashboardOut(
        config=RetentionConfigOut.model_validate(cfg),
        subscription=sub_status,
        referral_code=profile.referral_code,
        referred_by_used=profile.referred_by_user_id is not None,
        dinecash_balance=round(profile.dinecash_balance, 2),
        current_streak=profile.current_streak,
        longest_streak=profile.longest_streak,
        streak_target=cfg.streak_target_orders,
        next_streak_bonus=cfg.streak_bonus_dinecash,
        reward_history=[
            RewardTransactionOut(
                id=t.id,
                amount=t.amount,
                tx_type=t.tx_type,  # type: ignore[arg-type]
                source=t.source,
                description=t.description,
                is_simulated=t.is_simulated,
                created_at=t.created_at,
            )
            for t in tx_rows
        ],
        student_bundles=build_student_bundles(cfg),
        simulation_notice="Simulated prototype payments & DineCash rewards — prices and perks are configurable by Ops Admin.",
    )


async def subscribe_pass(
    db: AsyncSession, user: User, payload: SubscribePassRequest
) -> SubscriptionStatusOut:
    cfg = await get_or_create_config(db)
    price = cfg.weekly_pass_price if payload.plan_type == "weekly" else cfg.monthly_pass_price
    days = 7 if payload.plan_type == "weekly" else 30

    txn_id = "SBX-FREE-PASS"
    if price > 0:
        pay = process_sandbox_payment(amount=price, payment_method=payload.payment_method)
        txn_id = pay.txn_id

    # Mark any prior active subscriptions superseded
    prev_subs = (
        await db.execute(
            select(PassSubscriptionRecord).where(
                PassSubscriptionRecord.user_id == user.id,
                PassSubscriptionRecord.status == "active",
            )
        )
    ).scalars().all()
    for p in prev_subs:
        p.status = "expired"
        p.auto_renew = False

    now = datetime.now(timezone.utc)
    new_sub = PassSubscriptionRecord(
        user_id=user.id,
        plan_type=payload.plan_type,
        price_paid=price,
        status="active",
        auto_renew=True,
        sandbox_txn_id=txn_id,
        started_at=now,
        expires_at=now + timedelta(days=days),
    )
    db.add(new_sub)
    await db.commit()
    await db.refresh(new_sub)
    return compute_subscription_status(new_sub, cfg)


async def renew_pass(db: AsyncSession, user: User) -> SubscriptionStatusOut:
    cfg = await get_or_create_config(db)
    latest = await get_latest_subscription(db, user.id)
    if latest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No pass subscription found to renew.",
        )

    price = cfg.weekly_pass_price if latest.plan_type == "weekly" else cfg.monthly_pass_price
    days = 7 if latest.plan_type == "weekly" else 30

    if price > 0:
        pay = process_sandbox_payment(amount=price, payment_method="sandbox_upi_sim")
        latest.sandbox_txn_id = pay.txn_id

    now = datetime.now(timezone.utc)
    base_expiry = max(now, as_utc(latest.expires_at)) if latest.status == "active" else now
    latest.expires_at = base_expiry + timedelta(days=days)
    latest.status = "active"
    latest.auto_renew = True
    latest.cancelled_at = None
    latest.price_paid = price

    await db.commit()
    await db.refresh(latest)
    return compute_subscription_status(latest, cfg)


async def cancel_pass(db: AsyncSession, user: User) -> SubscriptionStatusOut:
    cfg = await get_or_create_config(db)
    latest = await get_latest_subscription(db, user.id)
    if latest is None or latest.status != "active":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active pass subscription to cancel.",
        )

    latest.status = "cancelled"
    latest.auto_renew = False
    latest.cancelled_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(latest)
    return compute_subscription_status(latest, cfg)


async def apply_referral_code(
    db: AsyncSession, user: User, referral_code: str
) -> RetentionDashboardOut:
    cfg = await get_or_create_config(db)
    my_profile = await get_or_create_profile(db, user)

    if my_profile.referred_by_user_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already redeemed a referral code.",
        )

    clean_code = referral_code.strip().upper()
    if clean_code == my_profile.referral_code.upper():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot apply your own referral code.",
        )

    referrer = (
        await db.execute(
            select(StudentRetentionProfileRecord).where(
                StudentRetentionProfileRecord.referral_code == clean_code
            )
        )
    ).scalar_one_or_none()
    if referrer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid referral code.",
        )

    my_profile.referred_by_user_id = referrer.user_id
    my_profile.dinecash_balance = round(my_profile.dinecash_balance + cfg.referral_bonus_referee, 2)
    referrer.dinecash_balance = round(referrer.dinecash_balance + cfg.referral_bonus_referrer, 2)

    db.add(
        RewardTransactionRecord(
            user_id=user.id,
            amount=cfg.referral_bonus_referee,
            tx_type="credit",
            source="referral",
            description=f"Referral welcome DineCash (code {clean_code})",
            is_simulated=True,
        )
    )
    db.add(
        RewardTransactionRecord(
            user_id=referrer.user_id,
            amount=cfg.referral_bonus_referrer,
            tx_type="credit",
            source="referral",
            description=f"Friend joined using your referral code ({user.email})",
            is_simulated=True,
        )
    )

    await db.commit()
    return await build_retention_dashboard(db, user)


async def record_streak_order(
    db: AsyncSession, user: User, order_code: Optional[str] = None
) -> RetentionDashboardOut:
    cfg = await get_or_create_config(db)
    profile = await get_or_create_profile(db, user)

    profile.current_streak += 1
    profile.longest_streak = max(profile.longest_streak, profile.current_streak)

    if profile.current_streak % cfg.streak_target_orders == 0:
        profile.total_streak_claims += 1
        profile.dinecash_balance = round(profile.dinecash_balance + cfg.streak_bonus_dinecash, 2)
        db.add(
            RewardTransactionRecord(
                user_id=user.id,
                amount=cfg.streak_bonus_dinecash,
                tx_type="credit",
                source="streak_bonus",
                description=(
                    f"{cfg.streak_target_orders}-meal streak milestone reached"
                    + (f" (Order #{order_code})" if order_code else "")
                ),
                is_simulated=True,
            )
        )

    await db.commit()
    return await build_retention_dashboard(db, user)


async def create_weekend_dineout_group(
    db: AsyncSession,
    user: User,
    payload: CreateDineoutGroupRequest,
) -> DineoutGroupOut:
    group_size = len(payload.friends)
    if group_size < 4 or group_size > 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Weekend Dineout groups must contain 4 to 6 friends.",
        )

    rest = (
        await db.execute(select(Restaurant).where(Restaurant.id == payload.restaurant_id))
    ).scalar_one_or_none()
    if rest is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found.")

    cfg = await get_or_create_config(db)
    profile = await get_or_create_profile(db, user)

    group_discount = round(payload.estimated_bill * (cfg.dineout_group_discount_pct / 100.0), 2)
    after_discount = max(0.0, payload.estimated_bill - group_discount)

    if payload.use_dinecash > profile.dinecash_balance:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient DineCash balance (₹{profile.dinecash_balance}).",
        )

    dinecash_applied = round(min(payload.use_dinecash, after_discount), 2)
    net_payable = round(max(0.0, after_discount - dinecash_applied), 2)
    per_person_cost = round(net_payable / group_size, 2)

    if dinecash_applied > 0:
        profile.dinecash_balance = round(profile.dinecash_balance - dinecash_applied, 2)
        db.add(
            RewardTransactionRecord(
                user_id=user.id,
                amount=dinecash_applied,
                tx_type="debit",
                source="dineout_split",
                description=f"Applied DineCash to Weekend Dineout '{payload.title}'",
                is_simulated=True,
            )
        )

    total_weight = sum(f.share_weight for f in payload.friends)
    split_breakdown: List[FriendBillBreakdown] = []
    running_sum = 0.0
    for idx, f in enumerate(payload.friends):
        if idx == len(payload.friends) - 1:
            due = round(max(0.0, net_payable - running_sum), 2)
        else:
            due = round(net_payable * (f.share_weight / total_weight), 2)
            running_sum += due
        split_breakdown.append(
            FriendBillBreakdown(name=f.name, share_weight=f.share_weight, amount_due=due)
        )

    invite_code = f"DINE-{uuid.uuid4().hex[:6].upper()}"
    group = WeekendDineoutGroupRecord(
        creator_user_id=user.id,
        restaurant_id=rest.id,
        title=payload.title,
        outing_time_label=payload.outing_time_label,
        group_size=group_size,
        friends=[s.model_dump() for s in split_breakdown],
        estimated_bill=payload.estimated_bill,
        dinecash_applied=dinecash_applied,
        net_payable_bill=net_payable,
        per_person_cost=per_person_cost,
        invite_code=invite_code,
        status="open",
    )
    db.add(group)
    await db.commit()
    await db.refresh(group)

    share_text = (
        f"Weekend Dineout at {rest.name} ({payload.outing_time_label})! "
        f"Group of {group_size} · Est. ₹{per_person_cost}/person after {int(cfg.dineout_group_discount_pct)}% "
        f"Mess Rescue group perk. Join with invite code {invite_code}."
    )

    return DineoutGroupOut(
        id=group.id,
        restaurant_id=rest.id,
        restaurant_name=rest.name,
        title=group.title,
        outing_time_label=group.outing_time_label,
        group_size=group.group_size,
        estimated_bill=group.estimated_bill,
        group_discount_amount=group_discount,
        dinecash_applied=group.dinecash_applied,
        net_payable_bill=group.net_payable_bill,
        per_person_cost=group.per_person_cost,
        split_breakdown=split_breakdown,
        invite_code=group.invite_code,
        invite_share_text=share_text,
        status=group.status,
        created_at=group.created_at,
    )
