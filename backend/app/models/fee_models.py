from datetime import datetime, timezone
from typing import Optional
import uuid
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class FeePolicyRecord(Base):
    __tablename__ = "fee_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    restaurant_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=True, index=True
    )
    hostel_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("hostels.id", ondelete="CASCADE"), nullable=True, index=True
    )
    delivery_slot: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    solo_delivery_cost: Mapped[float] = mapped_column(Float, default=35.0, nullable=False)
    total_batch_rider_cost: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    min_guaranteed_batch_size: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    swiggy_promo_subsidy_per_order: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    pro_pass_free_threshold: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    pro_pass_fee_cap: Mapped[float] = mapped_column(Float, default=9.0, nullable=False)
    semester_pass_free_threshold: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    semester_pass_fee_cap: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)

    minimum_guarantee_mode: Mapped[str] = mapped_column(
        String(40), default="fallback_to_solo_on_failure", nullable=False
    )
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    is_demo_assumption: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
