from datetime import date, datetime, timezone
from typing import Optional
import uuid
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class PooledBatchRecord(Base):
    __tablename__ = "meal_batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    hostel_id: Mapped[str] = mapped_column(
        ForeignKey("hostels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    meal_date: Mapped[date] = mapped_column(Date, nullable=False)
    meal_slot: Mapped[str] = mapped_column(String(24), default="dinner", nullable=False)
    delivery_slot: Mapped[str] = mapped_column(String(32), default="8:00 PM", nullable=False)
    drop_point_label: Mapped[str] = mapped_column(
        String(120), default="Main Security Porch", nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), default="Filling", nullable=False)
    min_orders_threshold: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    target_orders: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    max_capacity: Mapped[int] = mapped_column(Integer, default=35, nullable=False)
    current_order_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    base_solo_fee: Mapped[float] = mapped_column(Float, default=49.0, nullable=False)
    current_fee_per_order: Mapped[float] = mapped_column(Float, default=40.0, nullable=False)
    cutoff_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    rider_trip_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    failure_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fill_duration_mins: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    actual_prep_mins: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class BatchOrderRecord(Base):
    __tablename__ = "batch_orders"
    __table_args__ = (
        Index(
            "uq_batch_orders_active_student",
            "batch_id",
            "student_id",
            unique=True,
            sqlite_where=text("status IN ('active', 'confirmed')"),
            postgresql_where=text("status IN ('active', 'confirmed')"),
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    batch_id: Mapped[str] = mapped_column(
        ForeignKey("meal_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    hostel_id: Mapped[str] = mapped_column(
        ForeignKey("hostels.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    items: Mapped[list] = mapped_column(JSON, default=list)
    subtotal: Mapped[float] = mapped_column(Float, nullable=False)
    delivery_fee: Mapped[float] = mapped_column(Float, nullable=False)
    fulfillment_mode: Mapped[str] = mapped_column(
        String(32), default="pooled_batch", nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)
    special_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
