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
from app.models.order_lifecycle_models import LifecycleOrderRecord, OrderNotificationRecord
from app.schemas.order_lifecycle_schemas import (
    CancelOrderRequest,
    CheckoutOrderRequest,
    LifecycleOrderOut,
    OrderNotificationOut,
    TransitionOrderStatusRequest,
    UpsertCartRequest,
)
from app.services import order_lifecycle_service

router = APIRouter(prefix="/orders", tags=["Order Lifecycle"])


@router.post("/cart", response_model=LifecycleOrderOut)
async def upsert_cart(
    payload: UpsertCartRequest,
    ctx: AuthenticatedContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> LifecycleOrderOut:
    return await order_lifecycle_service.upsert_cart(db, payload, ctx)


@router.get("/cart", response_model=Optional[LifecycleOrderOut])
async def get_active_cart(
    ctx: AuthenticatedContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> Optional[LifecycleOrderOut]:
    cart = (
        await db.execute(
            select(LifecycleOrderRecord).where(
                LifecycleOrderRecord.student_id == ctx.user.id,
                LifecycleOrderRecord.status == "Cart",
            )
        )
    ).scalar_one_or_none()
    if cart is None:
        return None
    return await order_lifecycle_service.build_order_out(db, cart)


@router.post("/checkout", response_model=LifecycleOrderOut)
async def checkout_order(
    payload: CheckoutOrderRequest,
    ctx: AuthenticatedContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> LifecycleOrderOut:
    return await order_lifecycle_service.checkout_cart_order(db, payload, ctx)


@router.get("/notifications/me", response_model=List[OrderNotificationOut])
async def list_my_notifications(
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
) -> List[OrderNotificationOut]:
    rows = (
        await db.execute(
            select(OrderNotificationRecord)
            .where(OrderNotificationRecord.user_id == ctx.user.id)
            .order_by(OrderNotificationRecord.created_at.desc())
            .limit(30)
        )
    ).scalars().all()
    return [
        OrderNotificationOut(
            id=n.id,
            order_id=n.order_id,
            title=n.title,
            message=n.message,
            event_type=n.event_type,
            is_read=n.is_read,
            created_at=n.created_at,
        )
        for n in rows
    ]


@router.patch("/notifications/{notif_id}/read", response_model=OrderNotificationOut)
async def mark_notification_read(
    notif_id: str,
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
) -> OrderNotificationOut:
    notif = (
        await db.execute(
            select(OrderNotificationRecord).where(
                OrderNotificationRecord.id == notif_id,
                OrderNotificationRecord.user_id == ctx.user.id,
            )
        )
    ).scalar_one_or_none()
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    notif.is_read = True
    await db.commit()
    await db.refresh(notif)
    return OrderNotificationOut(
        id=notif.id,
        order_id=notif.order_id,
        title=notif.title,
        message=notif.message,
        event_type=notif.event_type,
        is_read=notif.is_read,
        created_at=notif.created_at,
    )


@router.get("", response_model=List[LifecycleOrderOut])
async def list_order_history(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
) -> List[LifecycleOrderOut]:
    stmt = select(LifecycleOrderRecord).order_by(LifecycleOrderRecord.created_at.desc())
    if ctx.role == "student":
        stmt = stmt.where(LifecycleOrderRecord.student_id == ctx.user.id)
    elif ctx.role == "hostel_rep":
        stmt = stmt.where(LifecycleOrderRecord.hostel_id == ctx.hostel_id)
    elif ctx.role == "restaurant_partner":
        stmt = stmt.where(LifecycleOrderRecord.restaurant_id == ctx.restaurant_id)

    rows = list((await db.execute(stmt.offset(offset).limit(limit))).scalars().all())
    return await order_lifecycle_service.build_orders_out_bulk(db, rows)


@router.get("/{order_id}", response_model=LifecycleOrderOut)
async def get_order_details(
    order_id: str,
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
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
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your restaurant order.")

    return await order_lifecycle_service.build_order_out(db, order)


@router.patch("/{order_id}/status", response_model=LifecycleOrderOut)
async def advance_order_status(
    order_id: str,
    payload: TransitionOrderStatusRequest,
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
) -> LifecycleOrderOut:
    return await order_lifecycle_service.transition_order_status(db, order_id, payload, ctx)


@router.post("/{order_id}/cancel", response_model=LifecycleOrderOut)
async def cancel_order(
    order_id: str,
    payload: CancelOrderRequest = CancelOrderRequest(),
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
) -> LifecycleOrderOut:
    return await order_lifecycle_service.cancel_lifecycle_order(db, order_id, payload.reason, ctx)
