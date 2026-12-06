from datetime import datetime, timezone
from typing import List, Optional
import uuid
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class Hostel(Base):
    __tablename__ = "hostels"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    campus_name: Mapped[str] = mapped_column(String(120), default="IIT Crest Campus")
    student_capacity: Mapped[int] = mapped_column(Integer, default=300)
    pilot_cohort: Mapped[str] = mapped_column(String(24), default="test")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    members: Mapped[List["HostelMember"]] = relationship(back_populates="hostel")


class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    cuisines: Mapped[list] = mapped_column(JSON, default=list)
    distance_km: Mapped[float] = mapped_column(Float, default=2.0)
    avg_prep_mins: Mapped[int] = mapped_column(Integer, default=15)
    base_solo_delivery_fee: Mapped[float] = mapped_column(Float, default=49.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    active_role: Mapped[str] = mapped_column(String(32), default="student", nullable=False)
    dietary_preferences: Mapped[list] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    roles: Mapped[List["UserRoleAssignment"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    hostel_memberships: Mapped[List["HostelMember"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserRoleAssignment(Base):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role", name="uq_user_role"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    hostel_id: Mapped[Optional[str]] = mapped_column(ForeignKey("hostels.id", ondelete="SET NULL"), nullable=True)
    restaurant_id: Mapped[Optional[str]] = mapped_column(ForeignKey("restaurants.id", ondelete="SET NULL"), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped["User"] = relationship(back_populates="roles")


class HostelMember(Base):
    __tablename__ = "hostel_members"
    __table_args__ = (UniqueConstraint("hostel_id", "user_id", name="uq_hostel_member"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    hostel_id: Mapped[str] = mapped_column(ForeignKey("hostels.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    room_number: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    member_role: Mapped[str] = mapped_column(String(32), default="student", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    hostel: Mapped["Hostel"] = relationship(back_populates="members")
    user: Mapped["User"] = relationship(back_populates="hostel_memberships")


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    order_code: Mapped[str] = mapped_column(String(24), nullable=False)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    hostel_id: Mapped[str] = mapped_column(ForeignKey("hostels.id"), nullable=False, index=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), nullable=False, index=True)
    subtotal: Mapped[float] = mapped_column(Float, nullable=False)
    delivery_fee: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="placed", nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
