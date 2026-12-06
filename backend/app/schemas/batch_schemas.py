from datetime import date, datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

BatchLifecycleStatus = Literal["Filling", "Confirmed", "Failed", "Cancelled"]
FulfillmentMode = Literal["pooled_batch", "regular_delivery_fallback", "cancelled"]


class OrderLineItem(BaseModel):
    dish_id: str = Field(min_length=1)
    dish_name: str = Field(min_length=1, max_length=160)
    restaurant_id: str = Field(min_length=1)
    quantity: int = Field(ge=1, le=20)
    unit_price: float = Field(gt=0)


class CreateBatchRequest(BaseModel):
    restaurant_id: str = Field(min_length=1)
    hostel_id: str = Field(min_length=1)
    meal_date: date
    meal_slot: str = Field(default="dinner")
    delivery_slot: str = Field(default="8:00 PM", min_length=2, max_length=32)
    drop_point_label: str = Field(default="Main Security Porch", min_length=2, max_length=120)
    min_orders_threshold: int = Field(default=5, ge=1, le=100)
    target_orders: int = Field(default=20, ge=1, le=200)
    max_capacity: int = Field(default=35, ge=1, le=300)
    base_solo_fee: float = Field(default=49.0, ge=0)
    cutoff_minutes_from_now: Optional[int] = Field(default=45, ge=1, le=720)
    cutoff_at: Optional[datetime] = None


class JoinBatchRequest(BaseModel):
    items: List[OrderLineItem] = Field(min_length=1)
    special_instructions: Optional[str] = Field(default=None, max_length=300)


class UpdateBatchOrderRequest(BaseModel):
    items: List[OrderLineItem] = Field(min_length=1)
    special_instructions: Optional[str] = Field(default=None, max_length=300)


class CancelBatchRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=240)
    cancel_entire_batch: bool = False


class BatchOrderOut(BaseModel):
    id: str
    batch_id: str
    student_id: str
    student_name: Optional[str] = None
    restaurant_id: str
    hostel_id: str
    items: List[OrderLineItem]
    subtotal: float
    delivery_fee: float
    fulfillment_mode: FulfillmentMode
    status: str
    special_instructions: Optional[str] = None
    created_at: datetime


class BatchDetailOut(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str
    hostel_id: str
    hostel_name: str
    meal_date: date
    meal_slot: str
    slot: str  # e.g. "8:00 PM"
    drop_point: str
    status: BatchLifecycleStatus
    current_orders: int
    min_orders_threshold: int
    target_orders: int
    max_capacity: int
    base_solo_fee: float
    current_fee_per_order: float
    cutoff_at: datetime
    seconds_remaining: int
    rider_trip_id: Optional[str] = None
    failure_reason: Optional[str] = None
    active_participants: List[BatchOrderOut] = []
    my_order: Optional[BatchOrderOut] = None
