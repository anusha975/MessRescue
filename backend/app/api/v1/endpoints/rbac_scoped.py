from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import (
    AuthenticatedContext,
    assert_hostel_access,
    assert_restaurant_access,
    require_roles,
)
from app.db.session import get_db
from app.models.auth_models import Hostel, HostelMember, Order, Restaurant, User
from app.schemas.auth_schemas import (
    HostelMemberOut,
    HostelOut,
    RestaurantOut,
    ScopedOrderOut,
)

router = APIRouter(tags=["RBAC & Scoped Resources"])


@router.get("/hostels", response_model=List[HostelOut])
async def list_hostels(db: AsyncSession = Depends(get_db)) -> List[Hostel]:
    """Public directory of campus hostels for student registration selection."""
    res = await db.execute(select(Hostel).order_by(Hostel.name))
    return list(res.scalars().all())


@router.get("/restaurants", response_model=List[RestaurantOut])
async def list_restaurants(
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
) -> List[Restaurant]:
    if ctx.role == "restaurant_partner" and ctx.restaurant_id:
        res = await db.execute(select(Restaurant).where(Restaurant.id == ctx.restaurant_id))
        return list(res.scalars().all())
    res = await db.execute(select(Restaurant).where(Restaurant.is_active.is_(True)).order_by(Restaurant.name))
    return list(res.scalars().all())


@router.get("/rbac/student/orders", response_model=List[ScopedOrderOut])
async def get_student_personal_orders(
    hostel_id: str | None = Query(default=None),
    ctx: AuthenticatedContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> List[Order]:
    """Students can access ONLY their permitted hostel and personal order records."""
    if hostel_id is not None:
        assert_hostel_access(ctx, hostel_id)

    res = await db.execute(
        select(Order)
        .where(Order.student_id == ctx.user.id, Order.hostel_id == ctx.hostel_id)
        .order_by(Order.created_at.desc())
    )
    return list(res.scalars().all())


@router.get("/rbac/hostel-rep/members", response_model=List[HostelMemberOut])
async def get_hostel_rep_members(
    hostel_id: str | None = Query(default=None),
    ctx: AuthenticatedContext = Depends(require_roles("hostel_rep", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> List[HostelMemberOut]:
    """Hostel Representatives can manage ONLY their assigned hostel."""
    target_hostel_id = hostel_id or ctx.hostel_id
    if not target_hostel_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hostel ID is required.",
        )

    assert_hostel_access(ctx, target_hostel_id)

    res = await db.execute(
        select(HostelMember, User)
        .join(User, User.id == HostelMember.user_id)
        .where(HostelMember.hostel_id == target_hostel_id)
    )
    return [
        HostelMemberOut(
            id=member.id,
            user_id=user.id,
            full_name=user.full_name,
            email=user.email,
            room_number=member.room_number,
            member_role=member.member_role,
            status=member.status,
        )
        for member, user in res.all()
    ]


@router.get("/rbac/restaurant/orders", response_model=List[ScopedOrderOut])
async def get_restaurant_orders(
    restaurant_id: str | None = Query(default=None),
    ctx: AuthenticatedContext = Depends(require_roles("restaurant_partner", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> List[Order]:
    """Restaurant Partners can access ONLY their own restaurant's orders."""
    target_restaurant_id = restaurant_id or ctx.restaurant_id
    if not target_restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Restaurant ID is required.",
        )

    assert_restaurant_access(ctx, target_restaurant_id)

    res = await db.execute(
        select(Order)
        .where(Order.restaurant_id == target_restaurant_id)
        .order_by(Order.created_at.desc())
    )
    return list(res.scalars().all())


@router.get("/rbac/admin/overview")
async def get_admin_operational_overview(
    ctx: AuthenticatedContext = Depends(require_roles("ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Only Swiggy Operations Admins can access cross-campus operational telemetry."""
    hostels_count = len((await db.execute(select(Hostel.id))).scalars().all())
    restaurants_count = len((await db.execute(select(Restaurant.id))).scalars().all())
    users_count = len((await db.execute(select(User.id))).scalars().all())
    orders_count = len((await db.execute(select(Order.id))).scalars().all())
    return {
        "authorized_admin": ctx.user.email,
        "hostels_count": hostels_count,
        "restaurants_count": restaurants_count,
        "users_count": users_count,
        "orders_count": orders_count,
    }
