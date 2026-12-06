from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import (
    AuthenticatedContext,
    assert_hostel_access,
    build_user_context,
    require_roles,
)
from app.core.security import decode_supabase_jwt
from app.db.session import get_db
from app.models.auth_models import User
from app.models.batch_models import PooledBatchRecord
from app.schemas.batch_schemas import (
    BatchDetailOut,
    CancelBatchRequest,
    CreateBatchRequest,
    JoinBatchRequest,
    UpdateBatchOrderRequest,
)
from app.services import batch_service
from app.services.realtime_hub import batch_realtime_hub

router = APIRouter(prefix="/batches", tags=["Pooled Ordering Engine"])


@router.get("", response_model=List[BatchDetailOut])
async def list_batches(
    hostel_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
) -> List[BatchDetailOut]:
    stmt = select(PooledBatchRecord).order_by(PooledBatchRecord.created_at.desc())

    if ctx.role in ("student", "hostel_rep"):
        target_hostel_id = hostel_id or ctx.hostel_id
        if not target_hostel_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="hostel_id required.")
        assert_hostel_access(ctx, target_hostel_id)
        stmt = stmt.where(PooledBatchRecord.hostel_id == target_hostel_id)
    elif ctx.role == "restaurant_partner":
        stmt = stmt.where(PooledBatchRecord.restaurant_id == ctx.restaurant_id)
    elif hostel_id:
        stmt = stmt.where(PooledBatchRecord.hostel_id == hostel_id)

    rows = list((await db.execute(stmt.offset(offset).limit(limit))).scalars().all())
    return await batch_service.build_batch_details_bulk(db, rows, viewer_user_id=ctx.user.id)


@router.post("", response_model=BatchDetailOut, status_code=status.HTTP_201_CREATED)
async def create_pooled_batch(
    payload: CreateBatchRequest,
    ctx: AuthenticatedContext = Depends(require_roles("hostel_rep", "restaurant_partner", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> BatchDetailOut:
    return await batch_service.create_batch(db, payload, ctx)


@router.get("/{batch_id}", response_model=BatchDetailOut)
async def get_batch_detail(
    batch_id: str,
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
) -> BatchDetailOut:
    batch = (
        await db.execute(select(PooledBatchRecord).where(PooledBatchRecord.id == batch_id))
    ).scalar_one_or_none()
    if batch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found.")

    if ctx.role in ("student", "hostel_rep"):
        assert_hostel_access(ctx, batch.hostel_id)
    elif ctx.role == "restaurant_partner" and ctx.restaurant_id != batch.restaurant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your restaurant batch.")

    return await batch_service.build_batch_detail(db, batch, viewer_user_id=ctx.user.id)


@router.post("/{batch_id}/join", response_model=BatchDetailOut)
async def join_pooled_batch(
    batch_id: str,
    payload: JoinBatchRequest,
    ctx: AuthenticatedContext = Depends(require_roles("student", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> BatchDetailOut:
    return await batch_service.join_batch(db, batch_id, payload, ctx)


@router.put("/{batch_id}/order", response_model=BatchDetailOut)
async def update_pooled_order(
    batch_id: str,
    payload: UpdateBatchOrderRequest,
    ctx: AuthenticatedContext = Depends(require_roles("student")),
    db: AsyncSession = Depends(get_db),
) -> BatchDetailOut:
    return await batch_service.update_batch_order(db, batch_id, payload, ctx)


@router.post("/{batch_id}/cancel", response_model=BatchDetailOut)
async def cancel_batch_or_order(
    batch_id: str,
    payload: CancelBatchRequest = CancelBatchRequest(),
    ctx: AuthenticatedContext = Depends(
        require_roles("student", "hostel_rep", "restaurant_partner", "ops_admin")
    ),
    db: AsyncSession = Depends(get_db),
) -> BatchDetailOut:
    return await batch_service.cancel_in_batch(db, batch_id, payload, ctx)


@router.post("/{batch_id}/close", response_model=BatchDetailOut)
async def close_pooled_batch(
    batch_id: str,
    ctx: AuthenticatedContext = Depends(require_roles("hostel_rep", "restaurant_partner", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> BatchDetailOut:
    return await batch_service.close_batch(db, batch_id, ctx)


@router.websocket("/{batch_id}/ws")
async def batch_live_websocket(
    websocket: WebSocket,
    batch_id: str,
    token: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> None:
    """Authenticated real-time WebSocket stream pushing pooled batch counter, fee & status updates."""
    raw_token = token
    auth_header = websocket.headers.get("authorization")
    if not raw_token and auth_header and auth_header.lower().startswith("bearer "):
        raw_token = auth_header.split(" ", 1)[1].strip()

    if not raw_token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        claims = decode_supabase_jwt(raw_token, settings)
        user = (await db.execute(select(User).where(User.id == claims.user_id))).scalar_one_or_none()
        if user is None or not user.is_active:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        ctx = await build_user_context(db, user)
        batch = (
            await db.execute(select(PooledBatchRecord).where(PooledBatchRecord.id == batch_id))
        ).scalar_one_or_none()
        if batch is None:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        if ctx.role in ("student", "hostel_rep"):
            assert_hostel_access(ctx, batch.hostel_id)
        elif ctx.role == "restaurant_partner" and ctx.restaurant_id != batch.restaurant_id:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
    except HTTPException:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await batch_realtime_hub.connect(batch_id, websocket)
    try:
        detail = await batch_service.build_batch_detail(db, batch, viewer_user_id=ctx.user.id)
        await websocket.send_json(detail.model_dump(mode="json"))

        while True:
            # Keep connection alive; ignore client pings
            await websocket.receive_text()
    except WebSocketDisconnect:
        batch_realtime_hub.disconnect(batch_id, websocket)
