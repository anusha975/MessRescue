from dataclasses import dataclass
from typing import Callable, List, Optional
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.security import SupabaseAuthClient, TokenClaims, decode_supabase_jwt
from app.db.session import get_db
from app.models.auth_models import Hostel, HostelMember, Restaurant, User, UserRoleAssignment
from app.schemas.auth_schemas import AppRole, ROLE_REDIRECT_MAP, UserProfileOut


@dataclass
class AuthenticatedContext:
    user: User
    role: AppRole
    hostel_id: Optional[str]
    restaurant_id: Optional[str]
    room_number: Optional[str]
    hostel_name: Optional[str]
    restaurant_name: Optional[str]

    def to_profile_out(self) -> UserProfileOut:
        return UserProfileOut(
            id=self.user.id,
            email=self.user.email,
            full_name=self.user.full_name,
            phone=self.user.phone,
            role=self.role,
            hostel_id=self.hostel_id,
            hostel_name=self.hostel_name,
            room_number=self.room_number,
            restaurant_id=self.restaurant_id,
            restaurant_name=self.restaurant_name,
            dietary_preferences=list(self.user.dietary_preferences or []),
            redirect_path=ROLE_REDIRECT_MAP[self.role],
        )


def get_supabase_client(settings: Settings = Depends(get_settings)) -> SupabaseAuthClient:
    return SupabaseAuthClient(settings=settings)


async def build_user_context(db: AsyncSession, user: User) -> AuthenticatedContext:
    role_res = await db.execute(
        select(UserRoleAssignment)
        .where(UserRoleAssignment.user_id == user.id)
        .order_by(UserRoleAssignment.is_primary.desc())
    )
    role_rows = role_res.scalars().all()

    primary_role_row = next(
        (r for r in role_rows if r.role == user.active_role),
        role_rows[0] if role_rows else None,
    )
    resolved_role: AppRole = (
        primary_role_row.role if primary_role_row else user.active_role  # type: ignore[assignment]
    )

    hostel_id = primary_role_row.hostel_id if primary_role_row else None
    restaurant_id = primary_role_row.restaurant_id if primary_role_row else None
    room_number: Optional[str] = None

    member_res = await db.execute(
        select(HostelMember)
        .where(HostelMember.user_id == user.id, HostelMember.status == "active")
        .limit(1)
    )
    membership = member_res.scalar_one_or_none()
    if membership:
        room_number = membership.room_number
        if not hostel_id:
            hostel_id = membership.hostel_id

    hostel_name: Optional[str] = None
    if hostel_id:
        h_res = await db.execute(select(Hostel.name).where(Hostel.id == hostel_id))
        hostel_name = h_res.scalar_one_or_none()

    restaurant_name: Optional[str] = None
    if restaurant_id:
        r_res = await db.execute(select(Restaurant.name).where(Restaurant.id == restaurant_id))
        restaurant_name = r_res.scalar_one_or_none()

    return AuthenticatedContext(
        user=user,
        role=resolved_role,
        hostel_id=hostel_id,
        restaurant_id=restaurant_id,
        room_number=room_number,
        hostel_name=hostel_name,
        restaurant_name=restaurant_name,
    )


async def get_current_user_context(
    authorization: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedContext:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header with Bearer token is required.",
        )

    token = authorization.split(" ", 1)[1].strip()
    claims: TokenClaims = decode_supabase_jwt(token, settings)

    res = await db.execute(select(User).where(User.id == claims.user_id))
    user = res.scalar_one_or_none()

    if user is None:
        # Auto-provision only as baseline 'student' if valid Supabase user does not yet exist locally
        if not claims.email:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User profile not found.",
            )
        user = User(
            id=claims.user_id,
            email=claims.email,
            full_name=claims.raw_claims.get("user_metadata", {}).get("full_name")
            or claims.email.split("@")[0],
            active_role="student",
        )
        db.add(user)
        db.add(UserRoleAssignment(user_id=user.id, role="student", is_primary=True))
        await db.commit()
        await db.refresh(user)

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact campus operations admin.",
        )

    return await build_user_context(db, user)


def require_roles(*allowed_roles: AppRole) -> Callable[..., AuthenticatedContext]:
    async def _guard(
        ctx: AuthenticatedContext = Depends(get_current_user_context),
    ) -> AuthenticatedContext:
        if ctx.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{ctx.role}' is not authorized for this resource.",
            )
        return ctx

    return _guard


def assert_hostel_access(ctx: AuthenticatedContext, target_hostel_id: str) -> None:
    if ctx.role == "ops_admin":
        return
    if ctx.hostel_id != target_hostel_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are only permitted to access your assigned hostel.",
        )


def assert_restaurant_access(ctx: AuthenticatedContext, target_restaurant_id: str) -> None:
    if ctx.role == "ops_admin":
        return
    if ctx.role != "restaurant_partner" or ctx.restaurant_id != target_restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are only permitted to access your assigned restaurant.",
        )
