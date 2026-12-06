from datetime import datetime, timezone
from typing import Optional
import uuid
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class SkipPredictionRecord(Base):
    __tablename__ = "skip_predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    hostel_id: Mapped[str] = mapped_column(
        ForeignKey("hostels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    meal_label: Mapped[str] = mapped_column(String(80), nullable=False)
    day_of_week: Mapped[str] = mapped_column(String(16), nullable=False)
    meal_slot: Mapped[str] = mapped_column(String(24), nullable=False)
    menu_items: Mapped[list] = mapped_column(JSON, default=list)

    # Predicted metrics (clearly separated from observed actuals)
    skip_probability: Mapped[float] = mapped_column(Float, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    predicted_demand: Mapped[int] = mapped_column(Integer, nullable=False)
    recommended_batch_opening_time: Mapped[str] = mapped_column(String(64), nullable=False)
    recommendation: Mapped[str] = mapped_column(String(160), nullable=False)

    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    is_demo_baseline: Mapped[bool] = mapped_column(Boolean, default=True)
    input_features: Mapped[dict] = mapped_column(JSON, default=dict)

    # Observed post-meal ground truth (populated later for evaluation & retraining)
    actual_skip_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    actual_backup_orders: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    created_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
