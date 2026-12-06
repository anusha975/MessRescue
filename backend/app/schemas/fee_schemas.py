from typing import Literal, Optional
from pydantic import BaseModel, Field

SubscriptionStatus = Literal["free", "pro_pass", "semester_pass"]
MinimumGuaranteeMode = Literal["fallback_to_solo_on_failure", "platform_absorbs_shortfall"]


class FeePolicyInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    restaurant_id: Optional[str] = None
    hostel_id: Optional[str] = None
    delivery_slot: Optional[str] = None
    solo_delivery_cost: float = Field(default=35.0, ge=0)
    total_batch_rider_cost: float = Field(default=100.0, ge=0)
    min_guaranteed_batch_size: int = Field(default=5, ge=1, le=200)
    swiggy_promo_subsidy_per_order: float = Field(default=0.0, ge=0)
    pro_pass_free_threshold: int = Field(default=10, ge=1)
    pro_pass_fee_cap: float = Field(default=9.0, ge=0)
    semester_pass_free_threshold: int = Field(default=5, ge=1)
    semester_pass_fee_cap: float = Field(default=5.0, ge=0)
    minimum_guarantee_mode: MinimumGuaranteeMode = "fallback_to_solo_on_failure"
    is_default: bool = False
    is_demo_assumption: bool = True


class FeePolicyOut(FeePolicyInput):
    id: str

    model_config = {"from_attributes": True}


class FeeCalculationRequest(BaseModel):
    total_delivery_cost: Optional[float] = Field(default=None, ge=0)
    solo_delivery_cost: Optional[float] = Field(default=None, ge=0)
    confirmed_orders: int = Field(ge=0, le=500)
    restaurant_id: Optional[str] = None
    hostel_id: Optional[str] = None
    delivery_slot: Optional[str] = None
    min_guaranteed_batch_size: Optional[int] = Field(default=None, ge=1)
    swiggy_promo_subsidy_per_order: Optional[float] = Field(default=None, ge=0)
    subscription_status: SubscriptionStatus = "free"
    minimum_guarantee_mode: Optional[MinimumGuaranteeMode] = None
    batch_failed_fallback: bool = False


class FeeComparisonOut(BaseModel):
    solo_delivery: float
    pooled_delivery: float
    potential_saving: float
    disclaimer: str


class FeeCalculationResponse(BaseModel):
    policy_name: str
    confirmed_orders: int
    effective_orders_divisor: int
    total_delivery_cost: float
    delivery_cost_per_order: float
    student_delivery_fee: float
    swiggy_subsidy: float
    pass_discount: float
    savings_per_student: float
    platform_contribution: float
    batch_total_platform_contribution: float
    minimum_guarantee_applied: bool
    batch_failed_fallback: bool
    subscription_status: SubscriptionStatus
    comparison: FeeComparisonOut
    is_demo_assumption: bool
