from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import (
    AuthenticatedContext,
    build_user_context,
    get_current_user_context,
    get_supabase_client,
)
from app.core.security import SupabaseAuthClient
from app.db.session import get_db
from app.models.auth_models import Hostel, HostelMember, User, UserRoleAssignment
from app.schemas.auth_schemas import (
    AuthSessionResponse,
    LoginRequest,
    PasswordResetRequest,
    ProfileUpdateRequest,
    RefreshTokenRequest,
    RegisterStudentRequest,
    UserProfileOut,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthSessionResponse, status_code=status.HTTP_201_CREATED)
async def register_student(
    payload: RegisterStudentRequest,
    db: AsyncSession = Depends(get_db),
    supabase: SupabaseAuthClient = Depends(get_supabase_client),
) -> AuthSessionResponse:
    hostel_res = await db.execute(select(Hostel).where(Hostel.id == payload.hostel_id))
    hostel = hostel_res.scalar_one_or_none()
    if hostel is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected hostel does not exist.",
        )

    existing_res = await db.execute(select(User).where(User.email == payload.email))
    if existing_res.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    auth_data = await supabase.sign_up_student(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        hostel_id=payload.hostel_id,
        room_number=payload.room_number,
    )

    supa_user = auth_data.get("user") or auth_data
    user_id = supa_user.get("id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase signup did not return a valid user ID.",
        )

    user = User(
        id=str(user_id),
        email=payload.email,
        full_name=payload.full_name,
        active_role="student",
    )
    db.add(user)
    db.add(
        UserRoleAssignment(
            user_id=user.id,
            role="student",
            hostel_id=hostel.id,
            is_primary=True,
        )
    )
    db.add(
        HostelMember(
            hostel_id=hostel.id,
            user_id=user.id,
            room_number=payload.room_number,
            member_role="student",
            status="active",
        )
    )
    await db.commit()
    await db.refresh(user)

    ctx = await build_user_context(db, user)
    session_obj = auth_data.get("session") or auth_data
    access_token = session_obj.get("access_token")
    refresh_token = session_obj.get("refresh_token")

    return AuthSessionResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=session_obj.get("expires_in"),
        requires_email_verification=access_token is None,
        user=ctx.to_profile_out(),
        message=(
            "Registration successful. Please verify your email to sign in."
            if access_token is None
            else "Registration successful and signed in."
        ),
    )


@router.post("/login", response_model=AuthSessionResponse)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
    supabase: SupabaseAuthClient = Depends(get_supabase_client),
) -> AuthSessionResponse:
    auth_data = await supabase.sign_in_with_password(
        email=payload.email,
        password=payload.password,
    )

    supa_user = auth_data.get("user") or {}
    user_id = str(supa_user.get("id", ""))
    res = await db.execute(select(User).where(User.id == user_id))
    user = res.scalar_one_or_none()

    if user is None:
        res_by_email = await db.execute(select(User).where(User.email == payload.email))
        user = res_by_email.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is authenticated but has no Mess Rescue profile assigned.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )

    ctx = await build_user_context(db, user)
    if payload.expected_role and ctx.role != payload.expected_role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"This portal is for '{payload.expected_role}' accounts. Your account role is '{ctx.role}'.",
        )

    return AuthSessionResponse(
        access_token=auth_data.get("access_token"),
        refresh_token=auth_data.get("refresh_token"),
        expires_in=auth_data.get("expires_in"),
        requires_email_verification=False,
        user=ctx.to_profile_out(),
        message="Signed in successfully.",
    )


@router.post("/refresh", response_model=dict)
async def refresh_session(
    payload: RefreshTokenRequest,
    supabase: SupabaseAuthClient = Depends(get_supabase_client),
) -> dict:
    data = await supabase.refresh_session(payload.refresh_token)
    return {
        "access_token": data.get("access_token"),
        "refresh_token": data.get("refresh_token"),
        "expires_in": data.get("expires_in"),
    }


@router.post("/password-reset")
async def request_password_reset(
    payload: PasswordResetRequest,
    supabase: SupabaseAuthClient = Depends(get_supabase_client),
) -> dict:
    await supabase.send_password_reset(email=payload.email, redirect_to=payload.redirect_to)
    return {
        "message": "If an account exists for that email, a password reset link has been sent."
    }


@router.post("/logout")
async def logout(
    authorization: Optional[str] = Header(default=None),
    supabase: SupabaseAuthClient = Depends(get_supabase_client),
) -> dict:
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        await supabase.sign_out(token)
    return {"message": "Signed out."}


@router.get("/me", response_model=UserProfileOut)
async def get_me(ctx: AuthenticatedContext = Depends(get_current_user_context)) -> UserProfileOut:
    return ctx.to_profile_out()


@router.patch("/me", response_model=UserProfileOut)
async def update_me(
    payload: ProfileUpdateRequest,
    ctx: AuthenticatedContext = Depends(get_current_user_context),
    db: AsyncSession = Depends(get_db),
) -> UserProfileOut:
    user = ctx.user
    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.phone is not None:
        user.phone = payload.phone
    if payload.dietary_preferences is not None:
        user.dietary_preferences = payload.dietary_preferences

    if payload.room_number is not None and ctx.hostel_id:
        mem_res = await db.execute(
            select(HostelMember).where(
                HostelMember.user_id == user.id,
                HostelMember.hostel_id == ctx.hostel_id,
            )
        )
        membership = mem_res.scalar_one_or_none()
        if membership:
            membership.room_number = payload.room_number

    await db.commit()
    await db.refresh(user)
    updated_ctx = await build_user_context(db, user)
    return updated_ctx.to_profile_out()
