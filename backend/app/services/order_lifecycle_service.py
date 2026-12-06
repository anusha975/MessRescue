from datetime import datetime, timezone
from typing import Dict, List, Optional, Set
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import AuthenticatedContext, assert_hostel_access
from app.models.auth_models import Hostel, Restaurant
from app.models.batch_models import PooledBatchRecord
from app.models.order_lifecycle_models import LifecycleOrderRecord, OrderNotificationRecord
from app.schemas.batch_schemas import CancelBatchRequest, JoinBatchRequest, OrderLineItem
from app.schemas.order_lifecycle_schemas import (
    CartItemInput,
    CheckoutOrderRequest,
    LifecycleOrderOut,
    OrderLifecycleStatus,
    StatusHistoryEntry,
    TransitionOrderStatusRequest,
    UpsertCartRequest,
)
from app.services import batch_service
from app.services.payment_sandbox import process_sandbox_payment

ALLOWED_TRANSITIONS: Dict[str, Set[str]] = {
    "Cart": {"Waiting for batch", "Cancelled"},
    "Waiting for batch": {"Batch confirmed", "Cancelled"},
    "Batch confirmed": {"Restaurant accepted", "Cancelled"},
    "Restaurant accepted": {"Preparing"},
    "Preparing": {"Ready for pickup"},
    "Ready for pickup": {"Dispatched"},
    "Dispatched": {"Delivered"},
    "Delivered": set(),
    "Cancelled": set(),
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_cart_items(items: List[CartItemInput], restaurant_id: str) -> float:
    subtotal = 0.0
    for item in items:
        if item.restaurant_id != restaurant_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Cart item '{item.dish_name}' belongs to restaurant '{item.restaurant_id}', "
                    f"not '{restaurant_id}'. Cross-restaurant carts are not permitted."
                ),
            )
        subtotal += item.unit_price * item.quantity
    return round(subtotal, 2)


async def _emit_notification(
    db: AsyncSession,
    user_id: str,
    order_id: str,
    title: str,
    message: str,
    event_type: str = "order_update",
) -> None:
    db.add(
        OrderNotificationRecord(
            user_id=user_id,
            order_id=order_id,
            title=title,
            message=message,
            event_type=event_type,
        )
    )


async def build_orders_out_bulk(
    db: AsyncSession,
    orders: List[LifecycleOrderRecord],
) -> List[LifecycleOrderOut]:
    """Hydrate order lifecycle DTOs in O(1) bulk queries to eliminate N+1 reads."""
    if not orders:
        return []

    rest_ids = {o.restaurant_id for o in orders}
    hostel_ids = {o.hostel_id for o in orders}
    batch_ids = {o.batch_id for o in orders if o.batch_id}

    rest_map: Dict[str, str] = dict(
        (await db.execute(select(Restaurant.id, Restaurant.name).where(Restaurant.id.in_(rest_ids)))).all()
    )
    hostel_map: Dict[str, str] = dict(
        (await db.execute(select(Hostel.id, Hostel.name).where(Hostel.id.in_(hostel_ids)))).all()
    )
    batch_map: Dict[str, PooledBatchRecord] = {}
    if batch_ids:
        batches_rows = (
            await db.execute(select(PooledBatchRecord).where(PooledBatchRecord.id.in_(batch_ids)))
        ).scalars().all()
        batch_map = {b.id: b for b in batches_rows}

    now = datetime.now(timezone.utc)
    results: List[LifecycleOrderOut] = []
    for order in orders:
        batch = batch_map.get(order.batch_id) if order.batch_id else None
        can_cancel = order.status == "Cart" or (
            order.status == "Waiting for batch"
            and (batch is None or (batch.status == "Filling" and batch_service.as_utc(batch.cutoff_at) > now))
        )
        results.append(
            LifecycleOrderOut(
                id=order.id,
                order_code=order.order_code,
                student_id=order.student_id,
                hostel_id=order.hostel_id,
                restaurant_id=order.restaurant_id,
                restaurant_name=rest_map.get(order.restaurant_id, order.restaurant_id),
                hostel_name=hostel_map.get(order.hostel_id, order.hostel_id),
                batch_id=order.batch_id,
                batch_status=batch.status if batch else None,
                batch_current_orders=batch.current_order_count if batch else None,
                batch_target_orders=batch.target_orders if batch else None,
                drop_point_label=order.drop_point_label,
                delivery_slot=order.delivery_slot,
                items=[CartItemInput.model_validate(i) for i in (order.items or [])],
                subtotal=order.subtotal,
                delivery_fee=order.delivery_fee,
                solo_delivery_fee=order.solo_delivery_fee,
                savings=order.savings,
                total_amount=order.total_amount,
                status=order.status,  # type: ignore[arg-type]
                payment_method=order.payment_method,
                sandbox_txn_id=order.sandbox_txn_id,
                payment_status=order.payment_status,
                special_instructions=order.special_instructions,
                can_cancel=can_cancel,
                status_history=[StatusHistoryEntry.model_validate(h) for h in (order.status_history or [])],
                created_at=order.created_at,
            )
        )
    return results


async def build_order_out(
    db: AsyncSession,
    order: LifecycleOrderRecord,
) -> LifecycleOrderOut:
    return (await build_orders_out_bulk(db, [order]))[0]


async def upsert_cart(
    db: AsyncSession,
    payload: UpsertCartRequest,
    ctx: AuthenticatedContext,
) -> LifecycleOrderOut:
    if not ctx.hostel_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student must belong to a hostel before creating a cart.",
        )

    rest = (
        await db.execute(select(Restaurant).where(Restaurant.id == payload.restaurant_id))
    ).scalar_one_or_none()
    if rest is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found.")

    subtotal = _validate_cart_items(payload.items, payload.restaurant_id)

    batch: Optional[PooledBatchRecord] = None
    if payload.batch_id:
        batch = (
            await db.execute(select(PooledBatchRecord).where(PooledBatchRecord.id == payload.batch_id))
        ).scalar_one_or_none()
        if batch is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked batch not found.")
        if batch.restaurant_id != payload.restaurant_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Batch restaurant does not match cart restaurant.",
            )
        assert_hostel_access(ctx, batch.hostel_id)

    solo_fee = batch.base_solo_fee if batch else rest.base_solo_delivery_fee
    projected_count = (batch.current_order_count + 1) if batch else 1
    pooled_fee = await batch_service.compute_batch_student_fee(
        db=db,
        restaurant_id=payload.restaurant_id,
        hostel_id=ctx.hostel_id,
        delivery_slot=payload.delivery_slot,
        base_solo_fee=solo_fee,
        min_orders_threshold=batch.min_orders_threshold if batch else 5,
        order_count=projected_count,
    )
    savings = round(max(0.0, solo_fee - pooled_fee), 2)
    total_amount = round(subtotal + pooled_fee, 2)

    existing_cart = (
        await db.execute(
            select(LifecycleOrderRecord).where(
                LifecycleOrderRecord.student_id == ctx.user.id,
                LifecycleOrderRecord.status == "Cart",
            )
        )
    ).scalar_one_or_none()

    if existing_cart is not None:
        existing_cart.restaurant_id = payload.restaurant_id
        existing_cart.hostel_id = ctx.hostel_id
        existing_cart.batch_id = batch.id if batch else None
        existing_cart.drop_point_label = payload.drop_point_label
        existing_cart.delivery_slot = payload.delivery_slot
        existing_cart.items = [i.model_dump() for i in payload.items]
        existing_cart.subtotal = subtotal
        existing_cart.delivery_fee = pooled_fee
        existing_cart.solo_delivery_fee = solo_fee
        existing_cart.savings = savings
        existing_cart.total_amount = total_amount
        existing_cart.special_instructions = payload.special_instructions
        order = existing_cart
    else:
        order = LifecycleOrderRecord(
            order_code=f"MR-{uuid.uuid4().hex[:6].upper()}",
            student_id=ctx.user.id,
            hostel_id=ctx.hostel_id,
            restaurant_id=payload.restaurant_id,
            batch_id=batch.id if batch else None,
            drop_point_label=payload.drop_point_label,
            delivery_slot=payload.delivery_slot,
            items=[i.model_dump() for i in payload.items],
            subtotal=subtotal,
            delivery_fee=pooled_fee,
            solo_delivery_fee=solo_fee,
            savings=savings,
            total_amount=total_amount,
            status="Cart",
            status_history=[
                {
                    "status": "Cart",
                    "timestamp": _now_iso(),
                    "actor_role": ctx.role,
                    "note": "Items added to restaurant-specific cart",
                }
            ],
            special_instructions=payload.special_instructions,
        )
        db.add(order)

    await db.commit()
    await db.refresh(order)
    return await build_order_out(db, order)


async def checkout_cart_order(
    db: AsyncSession,
    payload: CheckoutOrderRequest,
    ctx: AuthenticatedContext,
) -> LifecycleOrderOut:
    stmt = select(LifecycleOrderRecord).where(
        LifecycleOrderRecord.student_id == ctx.user.id,
        LifecycleOrderRecord.status == "Cart",
    )
    if payload.order_id:
        stmt = stmt.where(LifecycleOrderRecord.id == payload.order_id)

    order = (await db.execute(stmt)).scalar_one_or_none()
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active Cart found to checkout.",
        )

    target_batch_id = payload.batch_id or order.batch_id
    if not target_batch_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A pooled batch_id is required at checkout.",
        )

    # Validate single-restaurant cart items
    cart_items = [CartItemInput.model_validate(i) for i in (order.items or [])]
    subtotal = _validate_cart_items(cart_items, order.restaurant_id)

    # Run mock/sandbox payment gateway (never collects real credentials)
    pay_res = process_sandbox_payment(
        amount=round(subtotal + order.delivery_fee, 2),
        payment_method=payload.payment_method,
        simulate_outcome=payload.simulate_payment_outcome,
    )

    # Atomically join the pooled batch inside the transaction
    batch_detail = await batch_service.join_batch(
        db=db,
        batch_id=target_batch_id,
        payload=JoinBatchRequest(
            items=[
                OrderLineItem(
                    dish_id=i.dish_id,
                    dish_name=i.dish_name,
                    restaurant_id=i.restaurant_id,
                    quantity=i.quantity,
                    unit_price=i.unit_price,
                )
                for i in cart_items
            ],
            special_instructions=payload.special_instructions or order.special_instructions,
        ),
        ctx=ctx,
    )

    # Re-fetch order after join_batch commit and transition Cart -> Waiting for batch
    await db.refresh(order)
    order.batch_id = batch_detail.id
    order.delivery_fee = batch_detail.current_fee_per_order
    order.solo_delivery_fee = batch_detail.base_solo_fee
    order.savings = round(max(0.0, batch_detail.base_solo_fee - batch_detail.current_fee_per_order), 2)
    order.total_amount = round(subtotal + batch_detail.current_fee_per_order, 2)
    order.payment_method = pay_res.payment_method
    order.sandbox_txn_id = pay_res.txn_id
    order.payment_status = pay_res.payment_status
    order.status = "Waiting for batch"
    if payload.special_instructions is not None:
        order.special_instructions = payload.special_instructions

    history = list(order.status_history or [])
    history.append(
        {
            "status": "Waiting for batch",
            "timestamp": _now_iso(),
            "actor_role": ctx.role,
            "note": f"Sandbox payment {pay_res.txn_id} authorized; joined pool ({batch_detail.current_orders} orders).",
        }
    )
    order.status_history = history

    await _emit_notification(
        db=db,
        user_id=order.student_id,
        order_id=order.id,
        title=f"Order #{order.order_code} Joined Pool",
        message=f"Joined {batch_detail.restaurant_name} ({batch_detail.slot}) at ₹{int(order.delivery_fee)} delivery fee.",
        event_type="checkout_confirmed",
    )

    await db.commit()
    await db.refresh(order)
    return await build_order_out(db, order)


async def transition_order_status(
    db: AsyncSession,
    order_id: str,
    payload: TransitionOrderStatusRequest,
    ctx: AuthenticatedContext,
) -> LifecycleOrderOut:
    order = (
        await db.execute(select(LifecycleOrderRecord).where(LifecycleOrderRecord.id == order_id))
    ).scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    # Role scoping
    if ctx.role == "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot manually advance fulfillment statuses.",
        )
    if ctx.role == "restaurant_partner" and ctx.restaurant_id != order.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Restaurant partners can only update orders for their own restaurant.",
        )
    if ctx.role == "hostel_rep":
        assert_hostel_access(ctx, order.hostel_id)
        if payload.next_status != "Batch confirmed":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Hostel representatives can only confirm batch transitions for their hostel.",
            )

    allowed = ALLOWED_TRANSITIONS.get(order.status, set())
    if payload.next_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Invalid order transition from '{order.status}' to '{payload.next_status}'. "
                f"Allowed next statuses: {sorted(allowed) or ['None (terminal)']}"
            ),
        )

    order.status = payload.next_status
    history = list(order.status_history or [])
    history.append(
        {
            "status": payload.next_status,
            "timestamp": _now_iso(),
            "actor_role": ctx.role,
            "note": payload.note or f"Status updated to {payload.next_status}",
        }
    )
    order.status_history = history

    await _emit_notification(
        db=db,
        user_id=order.student_id,
        order_id=order.id,
        title=f"Order #{order.order_code}: {payload.next_status}",
        message=payload.note or f"Your pooled order is now '{payload.next_status}'.",
        event_type="status_update",
    )

    await db.commit()
    await db.refresh(order)
    return await build_order_out(db, order)


async def cancel_lifecycle_order(
    db: AsyncSession,
    order_id: str,
    reason: Optional[str],
    ctx: AuthenticatedContext,
) -> LifecycleOrderOut:
    order = (
        await db.execute(select(LifecycleOrderRecord).where(LifecycleOrderRecord.id == order_id))
    ).scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    if ctx.role == "student" and order.student_id != ctx.user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your order.")
    if ctx.role == "hostel_rep":
        assert_hostel_access(ctx, order.hostel_id)
    if ctx.role == "restaurant_partner" and order.restaurant_id != ctx.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Restaurant partners can only cancel orders belonging to their own restaurant.",
        )

    if "Cancelled" not in ALLOWED_TRANSITIONS.get(order.status, set()):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order in status '{order.status}' cannot be cancelled.",
        )

    if ctx.role == "student" and order.status == "Batch confirmed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Students cannot cancel once the batch is confirmed.",
        )

    # If waiting in an open pooled batch, remove from pool calculations via batch_service
    if order.status == "Waiting for batch" and order.batch_id:
        await batch_service.cancel_in_batch(
            db=db,
            batch_id=order.batch_id,
            payload=CancelBatchRequest(reason=reason),
            ctx=ctx,
        )
        await db.refresh(order)

    order.status = "Cancelled"
    order.cancelled_at = datetime.now(timezone.utc)
    if order.payment_status == "authorized_sandbox":
        order.payment_status = "refunded_sandbox"

    history = list(order.status_history or [])
    history.append(
        {
            "status": "Cancelled",
            "timestamp": _now_iso(),
            "actor_role": ctx.role,
            "note": reason or "Cancelled before batch cutoff",
        }
    )
    order.status_history = history

    await _emit_notification(
        db=db,
        user_id=order.student_id,
        order_id=order.id,
        title=f"Order #{order.order_code} Cancelled",
        message="Cancelled before cutoff and removed from pooled batch calculations.",
        event_type="order_cancelled",
    )

    await db.commit()
    await db.refresh(order)
    return await build_order_out(db, order)
