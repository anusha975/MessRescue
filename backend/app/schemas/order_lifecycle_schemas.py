from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

OrderLifecycleStatus = Literal[
    "Cart",
    "Waiting for batch",
    "Batch confirmed",
    "Restaurant accepted",
    "Preparing",
    "Ready for pickup",
    "Dispatched",
    "Delivered",
    "Cancelled",
]

SandboxPaymentMethod = Literal[
    "sandbox_upi_sim",
    "sandbox_wallet_sim",
    "sandbox_campus_credits",
]


class CartItemInput(BaseModel):
    dish_id: str = Field(min_length=1)
    dish_name: str = Field(min_length=1, max_length=160)
    restaurant_id: str = Field(min_length=1)
    quantity: int = Field(ge=1, le=20)
    unit_price: float = Field(gt=0)


class UpsertCartRequest(BaseModel):
    restaurant_id: str = Field(min_length=1)
    batch_id: Optional[str] = None
    drop_point_label: str = Field(default="Main Security Porch", min_length=2, max_length=120)
    delivery_slot: str = Field(default="8:00 PM", min_length=2, max_length=32)
    items: List[CartItemInput] = Field(min_length=1)
    special_instructions: Optional[str] = Field(default=None, max_length=300)


class CheckoutOrderRequest(BaseModel):
    order_id: Optional[str] = None
    batch_id: Optional[str] = None
    payment_method: SandboxPaymentMethod = "sandbox_upi_sim"
    simulate_payment_outcome: Literal["success", "declined"] = "success"
    special_instructions: Optional[str] = Field(default=None, max_length=300)


class TransitionOrderStatusRequest(BaseModel):
    next_status: OrderLifecycleStatus
    note: Optional[str] = Field(default=None, max_length=240)


class CancelOrderRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=240)


class StatusHistoryEntry(BaseModel):
    status: OrderLifecycleStatus
    timestamp: str
    actor_role: str
    note: Optional[str] = None


class LifecycleOrderOut(BaseModel):
    id: str
    order_code: str
    student_id: str
    hostel_id: str
    restaurant_id: str
    restaurant_name: str
    hostel_name: str
    batch_id: Optional[str] = None
    batch_status: Optional[str] = None
    batch_current_orders: Optional[int] = None
    batch_target_orders: Optional[int] = None
    drop_point_label: str
    delivery_slot: str
    items: List[CartItemInput]
    subtotal: float
    delivery_fee: float
    solo_delivery_fee: float
    savings: float
    total_amount: float
    status: OrderLifecycleStatus
    payment_method: str
    sandbox_txn_id: Optional[str] = None
    payment_status: str
    special_instructions: Optional[str] = None
    can_cancel: bool
    status_history: List[StatusHistoryEntry]
    created_at: datetime


class OrderNotificationOut(BaseModel):
    id: str
    order_id: Optional[str] = None
    title: str
    message: str
    event_type: str
    is_read: bool
    created_at: datetime
