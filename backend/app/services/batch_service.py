from collections import defaultdict
import asyncio
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuthenticatedContext, assert_hostel_access
from app.models.auth_models import Hostel, Restaurant, User
from app.models.batch_models import BatchOrderRecord, PooledBatchRecord
from app.schemas.batch_schemas import (
    BatchDetailOut,
    BatchOrderOut,
    CancelBatchRequest,
    CreateBatchRequest,
    JoinBatchRequest,
    OrderLineItem,
    UpdateBatchOrderRequest,
)
from app.services.fee_engine import calculate_dynamic_delivery_fee, resolve_fee_policy
from app.services.realtime_hub import batch_realtime_hub
from app.schemas.fee_schemas import FeeCalculationRequest


_BATCH_LOCKS: Dict[Tuple[int, str], asyncio.Lock] = defaultdict(asyncio.Lock)


def _get_batch_lock(batch_id: str) -> asyncio.Lock:
    loop_key = id(asyncio.get_running_loop())
    return _BATCH_LOCKS[(loop_key, batch_id)]


def as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


async def compute_batch_student_fee(
    db: AsyncSession,
    restaurant_id: str,
    hostel_id: str,
    delivery_slot: str,
    base_solo_fee: float,
    min_orders_threshold: int,
    order_count: int,
    failed_fallback: bool = False,
) -> float:
    """Resolve configurable fee policy and compute current pooled fee per order."""
    policy = await resolve_fee_policy(
        db=db,
        restaurant_id=restaurant_id,
        hostel_id=hostel_id,
        delivery_slot=delivery_slot,
    )
    calc = calculate_dynamic_delivery_fee(
        FeeCalculationRequest(
            solo_delivery_cost=base_solo_fee,
            confirmed_orders=order_count,
            restaurant_id=restaurant_id,
            hostel_id=hostel_id,
            delivery_slot=delivery_slot,
            min_guaranteed_batch_size=min_orders_threshold,
            batch_failed_fallback=failed_fallback,
        ),
        policy,
    )
    return calc.student_delivery_fee


def _validate_single_restaurant_items(items: List[OrderLineItem], batch_restaurant_id: str) -> float:
    subtotal = 0.0
    for item in items:
        if item.restaurant_id != batch_restaurant_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Dish '{item.dish_name}' belongs to restaurant '{item.restaurant_id}', "
                    f"not batch restaurant '{batch_restaurant_id}'. "
                    "Orders from different restaurants cannot be combined into the same rider trip."
                ),
            )
        subtotal += item.unit_price * item.quantity
    return round(subtotal, 2)


async def build_batch_details_bulk(
    db: AsyncSession,
    batches: List[PooledBatchRecord],
    viewer_user_id: Optional[str] = None,
) -> List[BatchDetailOut]:
    """Hydrate batch details in O(1) bulk queries to eliminate N+1 lookups on list endpoints."""
    if not batches:
        return []

    rest_ids = {b.restaurant_id for b in batches}
    hostel_ids = {b.hostel_id for b in batches}
    batch_ids = [b.id for b in batches]

    rest_map: Dict[str, str] = dict(
        (await db.execute(select(Restaurant.id, Restaurant.name).where(Restaurant.id.in_(rest_ids)))).all()
    )
    hostel_map: Dict[str, str] = dict(
        (await db.execute(select(Hostel.id, Hostel.name).where(Hostel.id.in_(hostel_ids)))).all()
    )

    orders_res = await db.execute(
        select(BatchOrderRecord, User.full_name)
        .outerjoin(User, User.id == BatchOrderRecord.student_id)
        .where(
            BatchOrderRecord.batch_id.in_(batch_ids),
            BatchOrderRecord.status != "cancelled",
        )
        .order_by(BatchOrderRecord.created_at.asc())
    )

    orders_by_batch: Dict[str, List[BatchOrderOut]] = {bid: [] for bid in batch_ids}
    my_order_by_batch: Dict[str, BatchOrderOut] = {}
    for ord_row, stu_name in orders_res.all():
        parsed_items = [OrderLineItem.model_validate(i) for i in (ord_row.items or [])]
        out = BatchOrderOut(
            id=ord_row.id,
            batch_id=ord_row.batch_id,
            student_id=ord_row.student_id,
            student_name=stu_name,
            restaurant_id=ord_row.restaurant_id,
            hostel_id=ord_row.hostel_id,
            items=parsed_items,
            subtotal=ord_row.subtotal,
            delivery_fee=ord_row.delivery_fee,
            fulfillment_mode=ord_row.fulfillment_mode,  # type: ignore[arg-type]
            status=ord_row.status,
            special_instructions=ord_row.special_instructions,
            created_at=ord_row.created_at,
        )
        orders_by_batch.setdefault(ord_row.batch_id, []).append(out)
        if viewer_user_id and ord_row.student_id == viewer_user_id:
            my_order_by_batch[ord_row.batch_id] = out

    now = datetime.now(timezone.utc)
    results: List[BatchDetailOut] = []
    for batch in batches:
        cutoff = as_utc(batch.cutoff_at)
        seconds_remaining = max(0, int((cutoff - now).total_seconds()))
        results.append(
            BatchDetailOut(
                id=batch.id,
                restaurant_id=batch.restaurant_id,
                restaurant_name=rest_map.get(batch.restaurant_id, batch.restaurant_id),
                hostel_id=batch.hostel_id,
                hostel_name=hostel_map.get(batch.hostel_id, batch.hostel_id),
                meal_date=batch.meal_date,
                meal_slot=batch.meal_slot,
                slot=batch.delivery_slot,
                drop_point=batch.drop_point_label,
                status=batch.status,  # type: ignore[arg-type]
                current_orders=batch.current_order_count,
                min_orders_threshold=batch.min_orders_threshold,
                target_orders=batch.target_orders,
                max_capacity=batch.max_capacity,
                base_solo_fee=batch.base_solo_fee,
                current_fee_per_order=batch.current_fee_per_order,
                cutoff_at=cutoff,
                seconds_remaining=seconds_remaining,
                rider_trip_id=batch.rider_trip_id,
                failure_reason=batch.failure_reason,
                active_participants=orders_by_batch.get(batch.id, []),
                my_order=my_order_by_batch.get(batch.id),
            )
        )
    return results


async def build_batch_detail(
    db: AsyncSession,
    batch: PooledBatchRecord,
    viewer_user_id: Optional[str] = None,
) -> BatchDetailOut:
    return (await build_batch_details_bulk(db, [batch], viewer_user_id=viewer_user_id))[0]


async def _broadcast_batch_state(db: AsyncSession, batch: PooledBatchRecord) -> BatchDetailOut:
    detail = await build_batch_detail(db, batch)
    await batch_realtime_hub.broadcast(batch.id, detail.model_dump(mode="json"))
    return detail


async def create_batch(
    db: AsyncSession,
    payload: CreateBatchRequest,
    ctx: AuthenticatedContext,
) -> BatchDetailOut:
    if payload.min_orders_threshold > payload.max_capacity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_orders_threshold cannot exceed max_capacity.",
        )

    rest = (
        await db.execute(select(Restaurant).where(Restaurant.id == payload.restaurant_id))
    ).scalar_one_or_none()
    if rest is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found.")

    hostel = (
        await db.execute(select(Hostel).where(Hostel.id == payload.hostel_id))
    ).scalar_one_or_none()
    if hostel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hostel not found.")

    if ctx.role == "hostel_rep":
        assert_hostel_access(ctx, payload.hostel_id)

    # Enforce 1 active batch per (restaurant, hostel, date, slot, drop_point)
    existing = (
        await db.execute(
            select(PooledBatchRecord).where(
                PooledBatchRecord.restaurant_id == payload.restaurant_id,
                PooledBatchRecord.hostel_id == payload.hostel_id,
                PooledBatchRecord.meal_date == payload.meal_date,
                PooledBatchRecord.delivery_slot == payload.delivery_slot,
                PooledBatchRecord.drop_point_label == payload.drop_point_label,
                PooledBatchRecord.status.in_(["Filling", "Confirmed"]),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active batch already exists for this restaurant, hostel, slot, and drop point.",
        )

    from datetime import timedelta

    cutoff_at = (
        as_utc(payload.cutoff_at)
        if payload.cutoff_at
        else datetime.now(timezone.utc) + timedelta(minutes=payload.cutoff_minutes_from_now or 45)
    )

    initial_fee = await compute_batch_student_fee(
        db=db,
        restaurant_id=payload.restaurant_id,
        hostel_id=payload.hostel_id,
        delivery_slot=payload.delivery_slot,
        base_solo_fee=payload.base_solo_fee,
        min_orders_threshold=payload.min_orders_threshold,
        order_count=1,
    )

    batch = PooledBatchRecord(
        restaurant_id=payload.restaurant_id,
        hostel_id=payload.hostel_id,
        meal_date=payload.meal_date,
        meal_slot=payload.meal_slot,
        delivery_slot=payload.delivery_slot,
        drop_point_label=payload.drop_point_label,
        status="Filling",
        min_orders_threshold=payload.min_orders_threshold,
        target_orders=payload.target_orders,
        max_capacity=payload.max_capacity,
        current_order_count=0,
        base_solo_fee=payload.base_solo_fee,
        current_fee_per_order=initial_fee,
        cutoff_at=cutoff_at,
        created_by=ctx.user.id,
        is_demo=rest.is_demo,
    )
    db.add(batch)
    await db.commit()
    await db.refresh(batch)

    return await _broadcast_batch_state(db, batch)


async def join_batch(
    db: AsyncSession,
    batch_id: str,
    payload: JoinBatchRequest,
    ctx: AuthenticatedContext,
) -> BatchDetailOut:
    async with _get_batch_lock(batch_id):
        return await _join_batch_locked(db, batch_id, payload, ctx)


async def _join_batch_locked(
    db: AsyncSession,
    batch_id: str,
    payload: JoinBatchRequest,
    ctx: AuthenticatedContext,
) -> BatchDetailOut:
    # Transactional row-level lock + populate_existing prevents duplicate joins & capacity races
    batch = (
        await db.execute(
            select(PooledBatchRecord)
            .where(PooledBatchRecord.id == batch_id)
            .execution_options(populate_existing=True)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if batch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")

    if ctx.role != "ops_admin":
        assert_hostel_access(ctx, batch.hostel_id)

    if batch.status != "Filling":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot join batch because its status is '{batch.status}'.",
        )

    if datetime.now(timezone.utc) >= as_utc(batch.cutoff_at):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Batch cutoff time has passed. Joining is closed.",
        )

    subtotal = _validate_single_restaurant_items(payload.items, batch.restaurant_id)

    # Duplicate active order check inside the locked transaction
    dup = (
        await db.execute(
            select(BatchOrderRecord).where(
                BatchOrderRecord.batch_id == batch.id,
                BatchOrderRecord.student_id == ctx.user.id,
                BatchOrderRecord.status.in_(["active", "confirmed"]),
            )
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have an active order in this batch. Update your existing order instead.",
        )

    active_orders = list(
        (
            await db.execute(
                select(BatchOrderRecord).where(
                    BatchOrderRecord.batch_id == batch.id,
                    BatchOrderRecord.status == "active",
                )
            )
        )
        .scalars()
        .all()
    )

    if len(active_orders) >= batch.max_capacity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Batch has reached maximum capacity.",
        )

    next_count = len(active_orders) + 1
    next_fee = await compute_batch_student_fee(
        db=db,
        restaurant_id=batch.restaurant_id,
        hostel_id=batch.hostel_id,
        delivery_slot=batch.delivery_slot,
        base_solo_fee=batch.base_solo_fee,
        min_orders_threshold=batch.min_orders_threshold,
        order_count=next_count,
    )

    new_order = BatchOrderRecord(
        batch_id=batch.id,
        student_id=ctx.user.id,
        restaurant_id=batch.restaurant_id,
        hostel_id=batch.hostel_id,
        items=[i.model_dump() for i in payload.items],
        subtotal=subtotal,
        delivery_fee=next_fee,
        fulfillment_mode="pooled_batch",
        status="active",
        special_instructions=payload.special_instructions,
    )
    db.add(new_order)

    # Update all active orders in the pool to reflect the newly unlocked fee tier
    for existing_ord in active_orders:
        existing_ord.delivery_fee = next_fee

    batch.current_order_count = next_count
    batch.current_fee_per_order = next_fee

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have an active order in this batch. Update your existing order instead.",
        ) from exc

    await db.refresh(batch)

    await _broadcast_batch_state(db, batch)
    return await build_batch_detail(db, batch, viewer_user_id=ctx.user.id)


async def update_batch_order(
    db: AsyncSession,
    batch_id: str,
    payload: UpdateBatchOrderRequest,
    ctx: AuthenticatedContext,
) -> BatchDetailOut:
    batch = (
        await db.execute(
            select(PooledBatchRecord)
            .where(PooledBatchRecord.id == batch_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if batch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")

    if batch.status != "Filling":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot modify order when batch status is '{batch.status}'.",
        )
    if datetime.now(timezone.utc) >= as_utc(batch.cutoff_at):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cutoff reached; order modifications are locked.",
        )

    order = (
        await db.execute(
            select(BatchOrderRecord).where(
                BatchOrderRecord.batch_id == batch.id,
                BatchOrderRecord.student_id == ctx.user.id,
                BatchOrderRecord.status == "active",
            )
        )
    ).scalar_one_or_none()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active order found for you in this batch.",
        )

    subtotal = _validate_single_restaurant_items(payload.items, batch.restaurant_id)
    order.items = [i.model_dump() for i in payload.items]
    order.subtotal = subtotal
    if payload.special_instructions is not None:
        order.special_instructions = payload.special_instructions

    await db.commit()
    await db.refresh(batch)

    await _broadcast_batch_state(db, batch)
    return await build_batch_detail(db, batch, viewer_user_id=ctx.user.id)


async def cancel_in_batch(
    db: AsyncSession,
    batch_id: str,
    payload: CancelBatchRequest,
    ctx: AuthenticatedContext,
) -> BatchDetailOut:
    batch = (
        await db.execute(
            select(PooledBatchRecord)
            .where(PooledBatchRecord.id == batch_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if batch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")

    if payload.cancel_entire_batch:
        if ctx.role not in ("hostel_rep", "restaurant_partner", "ops_admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only Hostel Reps, Restaurant Partners, or Ops Admins can cancel an entire batch.",
            )
        if ctx.role == "hostel_rep":
            assert_hostel_access(ctx, batch.hostel_id)
        if ctx.role == "restaurant_partner" and ctx.restaurant_id != batch.restaurant_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your restaurant batch.")

        active_orders = list(
            (
                await db.execute(
                    select(BatchOrderRecord).where(
                        BatchOrderRecord.batch_id == batch.id,
                        BatchOrderRecord.status.in_(["active", "confirmed"]),
                    )
                )
            )
            .scalars()
            .all()
        )
        now = datetime.now(timezone.utc)
        for o in active_orders:
            o.status = "cancelled"
            o.fulfillment_mode = "cancelled"
            o.cancelled_at = now
        batch.status = "Cancelled"
        batch.current_order_count = 0
        batch.failure_reason = payload.reason or "Cancelled by operations."

        await db.commit()
        await db.refresh(batch)
        await _broadcast_batch_state(db, batch)
        return await build_batch_detail(db, batch, viewer_user_id=ctx.user.id)

    # Student cancels their personal order before cutoff
    if batch.status != "Filling":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel order after batch transitioned to '{batch.status}'.",
        )
    if datetime.now(timezone.utc) >= as_utc(batch.cutoff_at):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cutoff time passed; order can no longer be cancelled from pool.",
        )

    order = (
        await db.execute(
            select(BatchOrderRecord).where(
                BatchOrderRecord.batch_id == batch.id,
                BatchOrderRecord.student_id == ctx.user.id,
                BatchOrderRecord.status == "active",
            )
        )
    ).scalar_one_or_none()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active order found for your account in this batch.",
        )

    order.status = "cancelled"
    order.fulfillment_mode = "cancelled"
    order.cancelled_at = datetime.now(timezone.utc)
    await db.flush()

    # Recompute pool calculations strictly excluding cancelled orders
    remaining_orders = list(
        (
            await db.execute(
                select(BatchOrderRecord).where(
                    BatchOrderRecord.batch_id == batch.id,
                    BatchOrderRecord.status == "active",
                )
            )
        )
        .scalars()
        .all()
    )
    remaining_count = len(remaining_orders)
    recalc_fee = await compute_batch_student_fee(
        db=db,
        restaurant_id=batch.restaurant_id,
        hostel_id=batch.hostel_id,
        delivery_slot=batch.delivery_slot,
        base_solo_fee=batch.base_solo_fee,
        min_orders_threshold=batch.min_orders_threshold,
        order_count=max(1, remaining_count),
    )
    for rem in remaining_orders:
        rem.delivery_fee = recalc_fee

    batch.current_order_count = remaining_count
    batch.current_fee_per_order = recalc_fee

    await db.commit()
    await db.refresh(batch)

    await _broadcast_batch_state(db, batch)
    return await build_batch_detail(db, batch, viewer_user_id=ctx.user.id)


async def close_batch(
    db: AsyncSession,
    batch_id: str,
    ctx: AuthenticatedContext,
) -> BatchDetailOut:
    """Close batch at cutoff: confirm single-restaurant rider trip if threshold met, else regular fallback."""
    if ctx.role not in ("hostel_rep", "restaurant_partner", "ops_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Hostel Reps, Restaurant Partners, or Ops Admins can close a batch.",
        )

    batch = (
        await db.execute(
            select(PooledBatchRecord)
            .where(PooledBatchRecord.id == batch_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if batch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")

    if ctx.role == "hostel_rep":
        assert_hostel_access(ctx, batch.hostel_id)
    if ctx.role == "restaurant_partner" and ctx.restaurant_id != batch.restaurant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your restaurant batch.")

    if batch.status != "Filling":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Batch is already '{batch.status}'.",
        )

    active_orders = list(
        (
            await db.execute(
                select(BatchOrderRecord).where(
                    BatchOrderRecord.batch_id == batch.id,
                    BatchOrderRecord.status == "active",
                )
            )
        )
        .scalars()
        .all()
    )

    active_count = len(active_orders)
    batch.current_order_count = active_count

    if active_count >= batch.min_orders_threshold:
        final_fee = await compute_batch_student_fee(
            db=db,
            restaurant_id=batch.restaurant_id,
            hostel_id=batch.hostel_id,
            delivery_slot=batch.delivery_slot,
            base_solo_fee=batch.base_solo_fee,
            min_orders_threshold=batch.min_orders_threshold,
            order_count=active_count,
        )
        batch.status = "Confirmed"
        batch.current_fee_per_order = final_fee
        batch.rider_trip_id = f"TRIP-{batch.restaurant_id[:6].upper()}-{batch.id[:6].upper()}"
        for ord_row in active_orders:
            ord_row.status = "confirmed"
            ord_row.fulfillment_mode = "pooled_batch"
            ord_row.delivery_fee = final_fee
    else:
        batch.status = "Failed"
        batch.current_fee_per_order = batch.base_solo_fee
        batch.failure_reason = (
            f"Minimum threshold not met ({active_count}/{batch.min_orders_threshold} orders). "
            "Orders converted to regular delivery fallback."
        )
        for ord_row in active_orders:
            ord_row.status = "fallback_regular"
            ord_row.fulfillment_mode = "regular_delivery_fallback"
            ord_row.delivery_fee = batch.base_solo_fee

    await db.commit()
    await db.refresh(batch)

    await _broadcast_batch_state(db, batch)
    return await build_batch_detail(db, batch, viewer_user_id=ctx.user.id)
