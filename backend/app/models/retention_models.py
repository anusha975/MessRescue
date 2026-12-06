from datetime import datetime, timezone
from typing import Optional
import uuid
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class RetentionConfigRecord(Base):
    __tablename__ = "retention_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), default="Campus Prototype Rewards Policy", nullable=False)
    weekly_pass_price: Mapped[float] = mapped_column(Float, default=29.0, nullable=False)
    monthly_pass_price: Mapped[float] = mapped_column(Float, default=99.0, nullable=False)
    pass_fee_cap: Mapped[float] = mapped_column(Float, default=9.0, nullable=False)
    pass_free_fee_min_orders: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    student_bundle_discount_pct: Mapped[float] = mapped_column(Float, default=15.0, nullable=False)
    referral_bonus_referrer: Mapped[float] = mapped_column(Float, default=30.0, nullable=False)
    referral_bonus_referee: Mapped[float] = mapped_column(Float, default=25.0, nullable=False)
    streak_target_orders: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    streak_bonus_dinecash: Mapped[float] = mapped_column(Float, default=40.0, nullable=False)
    dineout_group_discount_pct: Mapped[float] = mapped_column(Float, default=12.0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PassSubscriptionRecord(Base):
    __tablename__ = "pass_subscriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_type: Mapped[str] = mapped_column(String(24), nullable=False)  # weekly | monthly
    price_paid: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)  # active | cancelled | expired
    auto_renew: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sandbox_txn_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class StudentRetentionProfileRecord(Base):
    __tablename__ = "student_retention_profiles"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    referral_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    referred_by_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    dinecash_balance: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    current_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    longest_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_streak_claims: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class RewardTransactionRecord(Base):
    __tablename__ = "reward_transactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    tx_type: Mapped[str] = mapped_column(String(16), nullable=False)  # credit | debit
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WeekendDineoutGroupRecord(Base):
    __tablename__ = "weekend_dineout_groups"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    creator_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    outing_time_label: Mapped[str] = mapped_column(String(64), nullable=False)
    group_size: Mapped[int] = mapped_column(Integer, nullable=False)
    friends: Mapped[list] = mapped_column(JSON, default=list)
    estimated_bill: Mapped[float] = mapped_column(Float, nullable=False)
    dinecash_applied: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    net_payable_bill: Mapped[float] = mapped_column(Float, nullable=False)
    per_person_cost: Mapped[float] = mapped_column(Float, nullable=False)
    invite_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
