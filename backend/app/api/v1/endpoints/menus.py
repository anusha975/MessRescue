from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import (
    AuthenticatedContext,
    assert_hostel_access,
    require_roles,
)
from app.db.session import get_db
from app.models.menu_models import MessMenuSlot, MessMenuUpload
from app.schemas.menu_schemas import (
    CANONICAL_DAYS,
    CANONICAL_SLOTS,
    DayMenuStructured,
    MealSlotEntry,
    MenuExtractionResponse,
    MenuValidateRequest,
    MenuVerifyRequest,
    ValidationReportOut,
    VerifiedMenuSlotOut,
    WeeklyMenuResponse,
)
from app.services.menu_extractor import MenuVisionExtractor
from app.services.menu_validator import validate_weekly_menu

router = APIRouter(prefix="/menus", tags=["AI Mess Menu Intelligence"])

DAY_TO_INDEX: Dict[str, int] = {day: idx for idx, day in enumerate(CANONICAL_DAYS)}


def get_menu_extractor(settings: Settings = Depends(get_settings)) -> MenuVisionExtractor:
    return MenuVisionExtractor(settings=settings)


def _slots_to_structured_days(slots: List[MessMenuSlot]) -> List[DayMenuStructured]:
    grouped: Dict[str, dict] = {}
    for s in slots:
        day_dict = grouped.setdefault(s.day_of_week, {"day": s.day_of_week})
        day_dict[s.meal_slot] = MealSlotEntry(
            items=list(s.items or []),
            category=s.category,  # type: ignore[arg-type]
            confidence=s.ai_confidence,
        )
    ordered = sorted(
        grouped.values(),
        key=lambda d: DAY_TO_INDEX.get(d["day"], 99),
    )
    return [DayMenuStructured.model_validate(d) for d in ordered]


@router.post("/extract", response_model=MenuExtractionResponse, status_code=status.HTTP_201_CREATED)
async def extract_weekly_menu(
    file: UploadFile = File(...),
    week_start_date: date = Form(...),
    hostel_id: Optional[str] = Form(default=None),
    ctx: AuthenticatedContext = Depends(require_roles("hostel_rep", "ops_admin")),
    db: AsyncSession = Depends(get_db),
    extractor: MenuVisionExtractor = Depends(get_menu_extractor),
) -> MenuExtractionResponse:
    """Upload a JPG, PNG, or PDF weekly mess menu for OCR/Vision extraction into unverified draft JSON."""
    target_hostel_id = hostel_id or ctx.hostel_id
    if not target_hostel_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="hostel_id is required.",
        )
    assert_hostel_access(ctx, target_hostel_id)

    file_bytes = await file.read()
    mime_type = extractor.validate_upload(file.filename or "", file.content_type, file_bytes)

    result = await extractor.extract(
        file_bytes=file_bytes,
        filename=file.filename or "menu_upload",
        mime_type=mime_type,
    )
    validation = validate_weekly_menu(result.days)

    upload = MessMenuUpload(
        hostel_id=target_hostel_id,
        uploaded_by=ctx.user.id,
        file_name=file.filename or "menu_upload",
        mime_type=mime_type,
        week_start_date=week_start_date,
        extraction_status="extracted",
        extractor_provider=result.extractor_provider,
        avg_confidence=result.avg_confidence,
        validation_report=validation.model_dump(),
        raw_ai_json=result.raw_payload,
        is_demo=result.is_demo,
    )
    db.add(upload)
    await db.flush()

    for day_obj in result.days:
        day_idx = DAY_TO_INDEX[day_obj.day]
        meal_dt = week_start_date + timedelta(days=day_idx)
        for slot_name in CANONICAL_SLOTS:
            entry: Optional[MealSlotEntry] = getattr(day_obj, slot_name)
            if entry is None:
                continue
            db.add(
                MessMenuSlot(
                    upload_id=upload.id,
                    hostel_id=target_hostel_id,
                    week_start_date=week_start_date,
                    meal_date=meal_dt,
                    day_of_week=day_obj.day,
                    day_index=day_idx,
                    meal_slot=slot_name,
                    items=entry.items,
                    category=entry.category,
                    ai_confidence=entry.confidence,
                    is_edited=False,
                    extraction_status="extracted",
                    is_demo=result.is_demo,
                )
            )

    await db.commit()
    await db.refresh(upload)

    return MenuExtractionResponse(
        upload_id=upload.id,
        hostel_id=upload.hostel_id,
        week_start_date=upload.week_start_date,
        file_name=upload.file_name,
        extraction_status="extracted",
        extractor_provider=upload.extractor_provider,
        requires_verification=True,
        avg_confidence=upload.avg_confidence,
        days=result.days,
        validation_report=validation,
        is_demo=upload.is_demo,
        created_at=upload.created_at,
    )


@router.post("/{upload_id}/validate", response_model=ValidationReportOut)
async def validate_menu_draft(
    upload_id: str,
    payload: MenuValidateRequest,
    ctx: AuthenticatedContext = Depends(require_roles("hostel_rep", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> ValidationReportOut:
    """Validate edited menu data for missing days, duplicate dishes, and category mismatches."""
    res = await db.execute(select(MessMenuUpload).where(MessMenuUpload.id == upload_id))
    upload = res.scalar_one_or_none()
    if upload is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu upload not found.")
    assert_hostel_access(ctx, upload.hostel_id)
    return validate_weekly_menu(payload.days)


@router.put("/{upload_id}/verify", response_model=MenuExtractionResponse)
async def verify_and_publish_menu(
    upload_id: str,
    payload: MenuVerifyRequest,
    ctx: AuthenticatedContext = Depends(require_roles("hostel_rep", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> MenuExtractionResponse:
    """Hostel Rep verifies and publishes the edited menu after passing validation checks."""
    res = await db.execute(select(MessMenuUpload).where(MessMenuUpload.id == upload_id))
    upload = res.scalar_one_or_none()
    if upload is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu upload not found.")
    assert_hostel_access(ctx, upload.hostel_id)

    validation = validate_weekly_menu(payload.days)
    if validation.has_errors or (not payload.allow_warnings and not validation.is_valid):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": "Menu verification failed validation checks. Resolve errors before publishing.",
                "validation_report": validation.model_dump(),
            },
        )

    # Compare against prior slots to track edited items
    old_res = await db.execute(select(MessMenuSlot).where(MessMenuSlot.upload_id == upload.id))
    old_slots = {(s.day_of_week, s.meal_slot): s for s in old_res.scalars().all()}

    await db.execute(delete(MessMenuSlot).where(MessMenuSlot.upload_id == upload.id))

    now = datetime.now(timezone.utc)
    for day_obj in payload.days:
        day_idx = DAY_TO_INDEX[day_obj.day]
        meal_dt = upload.week_start_date + timedelta(days=day_idx)
        for slot_name in CANONICAL_SLOTS:
            entry: Optional[MealSlotEntry] = getattr(day_obj, slot_name)
            if entry is None:
                continue
            prev = old_slots.get((day_obj.day, slot_name))
            edited = (
                prev is None
                or list(prev.items or []) != entry.items
                or prev.category != entry.category
            )
            db.add(
                MessMenuSlot(
                    upload_id=upload.id,
                    hostel_id=upload.hostel_id,
                    week_start_date=upload.week_start_date,
                    meal_date=meal_dt,
                    day_of_week=day_obj.day,
                    day_index=day_idx,
                    meal_slot=slot_name,
                    items=[i.strip() for i in entry.items if i.strip()],
                    category=entry.category,
                    ai_confidence=entry.confidence,
                    is_edited=edited,
                    extraction_status="verified",
                    verified_by=ctx.user.id,
                    verified_at=now,
                    is_demo=upload.is_demo,
                )
            )

    upload.extraction_status = "verified"
    upload.verified_by = ctx.user.id
    upload.verified_at = now
    upload.validation_report = validation.model_dump()
    await db.commit()
    await db.refresh(upload)

    return MenuExtractionResponse(
        upload_id=upload.id,
        hostel_id=upload.hostel_id,
        week_start_date=upload.week_start_date,
        file_name=upload.file_name,
        extraction_status="verified",
        extractor_provider=upload.extractor_provider,
        requires_verification=False,
        avg_confidence=upload.avg_confidence,
        days=payload.days,
        validation_report=validation,
        is_demo=upload.is_demo,
        created_at=upload.created_at,
    )


@router.get("/drafts", response_model=List[MenuExtractionResponse])
async def list_menu_drafts(
    hostel_id: Optional[str] = Query(default=None),
    ctx: AuthenticatedContext = Depends(require_roles("hostel_rep", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> List[MenuExtractionResponse]:
    """List extracted and verified menu uploads for Hostel Rep review."""
    target_hostel_id = hostel_id or ctx.hostel_id
    if not target_hostel_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="hostel_id is required.")
    assert_hostel_access(ctx, target_hostel_id)

    uploads_res = await db.execute(
        select(MessMenuUpload)
        .where(MessMenuUpload.hostel_id == target_hostel_id)
        .order_by(MessMenuUpload.created_at.desc())
    )
    uploads = uploads_res.scalars().all()

    responses: List[MenuExtractionResponse] = []
    for u in uploads:
        slots_res = await db.execute(
            select(MessMenuSlot)
            .where(MessMenuSlot.upload_id == u.id)
            .order_by(MessMenuSlot.day_index)
        )
        slots = list(slots_res.scalars().all())
        days = _slots_to_structured_days(slots)
        validation = validate_weekly_menu(days)
        responses.append(
            MenuExtractionResponse(
                upload_id=u.id,
                hostel_id=u.hostel_id,
                week_start_date=u.week_start_date,
                file_name=u.file_name,
                extraction_status=u.extraction_status,  # type: ignore[arg-type]
                extractor_provider=u.extractor_provider,
                requires_verification=u.extraction_status != "verified",
                avg_confidence=u.avg_confidence,
                days=days,
                validation_report=validation,
                is_demo=u.is_demo,
                created_at=u.created_at,
            )
        )
    return responses


@router.get("", response_model=WeeklyMenuResponse)
async def get_verified_weekly_menu(
    hostel_id: Optional[str] = Query(default=None),
    week_start_date: Optional[date] = Query(default=None),
    ctx: AuthenticatedContext = Depends(require_roles("student", "hostel_rep", "ops_admin")),
    db: AsyncSession = Depends(get_db),
) -> WeeklyMenuResponse:
    """Students and reps retrieve ONLY verified weekly menus for their permitted hostel."""
    target_hostel_id = hostel_id or ctx.hostel_id
    if not target_hostel_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="hostel_id is required.")
    assert_hostel_access(ctx, target_hostel_id)

    stmt = select(MessMenuSlot).where(
        MessMenuSlot.hostel_id == target_hostel_id,
        MessMenuSlot.extraction_status == "verified",
    )
    if week_start_date:
        stmt = stmt.where(MessMenuSlot.week_start_date == week_start_date)

    stmt = stmt.order_by(MessMenuSlot.week_start_date.desc(), MessMenuSlot.day_index.asc())
    res = await db.execute(stmt)
    slots = list(res.scalars().all())

    if not slots:
        return WeeklyMenuResponse(
            hostel_id=target_hostel_id,
            week_start_date=week_start_date,
            status="empty",
            days=[],
            slots=[],
        )

    latest_week = week_start_date or slots[0].week_start_date
    week_slots = [s for s in slots if s.week_start_date == latest_week]

    return WeeklyMenuResponse(
        hostel_id=target_hostel_id,
        week_start_date=latest_week,
        status="verified",
        days=_slots_to_structured_days(week_slots),
        slots=[
            VerifiedMenuSlotOut(
                id=s.id,
                day=s.day_of_week,  # type: ignore[arg-type]
                day_index=s.day_index,
                meal_date=s.meal_date,
                meal_slot=s.meal_slot,  # type: ignore[arg-type]
                items=list(s.items or []),
                category=s.category,  # type: ignore[arg-type]
                ai_confidence=s.ai_confidence,
                is_edited=s.is_edited,
                extraction_status="verified",
            )
            for s in week_slots
        ],
    )
