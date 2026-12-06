from datetime import date, datetime, timezone
from typing import List, Optional
import uuid
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class MessMenuUpload(Base):
    __tablename__ = "mess_menu_uploads"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    hostel_id: Mapped[str] = mapped_column(ForeignKey("hostels.id", ondelete="CASCADE"), nullable=False, index=True)
    uploaded_by: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    week_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    extraction_status: Mapped[str] = mapped_column(String(24), default="extracted", nullable=False)
    extractor_provider: Mapped[str] = mapped_column(String(64), default="gemini_vision", nullable=False)
    avg_confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    validation_report: Mapped[dict] = mapped_column(JSON, default=dict)
    raw_ai_json: Mapped[dict] = mapped_column(JSON, default=dict)
    verified_by: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    slots: Mapped[List["MessMenuSlot"]] = relationship(
        back_populates="upload", cascade="all, delete-orphan"
    )


class MessMenuSlot(Base):
    __tablename__ = "mess_menus"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    upload_id: Mapped[str] = mapped_column(
        ForeignKey("mess_menu_uploads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    hostel_id: Mapped[str] = mapped_column(ForeignKey("hostels.id", ondelete="CASCADE"), nullable=False, index=True)
    week_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    meal_date: Mapped[date] = mapped_column(Date, nullable=False)
    day_of_week: Mapped[str] = mapped_column(String(16), nullable=False)
    day_index: Mapped[int] = mapped_column(Integer, nullable=False)
    meal_slot: Mapped[str] = mapped_column(String(24), nullable=False)
    items: Mapped[list] = mapped_column(JSON, default=list)
    category: Mapped[str] = mapped_column(String(24), default="vegetarian", nullable=False)
    ai_confidence: Mapped[float] = mapped_column(Float, default=0.9, nullable=False)
    is_edited: Mapped[bool] = mapped_column(Boolean, default=False)
    extraction_status: Mapped[str] = mapped_column(String(24), default="extracted", nullable=False)
    verified_by: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    upload: Mapped["MessMenuUpload"] = relationship(back_populates="slots")
