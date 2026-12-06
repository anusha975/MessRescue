from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

PassPlanType = Literal["weekly", "monthly"]
PassStatusType = Literal["active", "cancelled", "expired", "none"]


class RetentionConfigIn(BaseModel):
    weekly_pass_price: float = Field(default=29.0, ge=0)
    monthly_pass_price: float = Field(default=99.0, ge=0)
    pass_fee_cap: float = Field(default=9.0, ge=0)
    pass_free_fee_min_orders: int = Field(default=10, ge=1, le=100)
    student_bundle_discount_pct: float = Field(default=15.0, ge=0, le=80)
    referral_bonus_referrer: float = Field(default=30.0, ge=0)
    referral_bonus_referee: float = Field(default=25.0, ge=0)
    streak_target_orders: int = Field(default=5, ge=1, le=50)
    streak_bonus_dinecash: float = Field(default=40.0, ge=0)
    dineout_group_discount_pct: float = Field(default=12.0, ge=0, le=60)


class RetentionConfigOut(RetentionConfigIn):
    id: str
    name: str
    is_simulated: bool = True

    model_config = {"from_attributes": True}


class SubscribePassRequest(BaseModel):
    plan_type: PassPlanType
    payment_method: Literal["sandbox_upi_sim", "sandbox_wallet_sim"] = "sandbox_upi_sim"


class SubscriptionStatusOut(BaseModel):
    subscription_id: Optional[str] = None
    plan_type: Optional[PassPlanType] = None
    status: PassStatusType
    auto_renew: bool = False
    price_paid: float = 0.0
    expires_at: Optional[datetime] = None
    days_remaining: int = 0
    discount_eligible: bool
    fee_cap: Optional[float] = None
    free_fee_min_orders: Optional[int] = None
    bundle_discount_pct: float = 0.0
    sandbox_txn_id: Optional[str] = None


class StudentBundleOut(BaseModel):
    id: str
    title: str
    restaurant_name: str
    items: List[str]
    regular_price: float
    student_bundle_price: float
    pass_holder_price: float
    savings: float


class RewardTransactionOut(BaseModel):
    id: str
    amount: float
    tx_type: Literal["credit", "debit"]
    source: str
    description: str
    is_simulated: bool = True
    created_at: datetime


class RetentionDashboardOut(BaseModel):
    config: RetentionConfigOut
    subscription: SubscriptionStatusOut
    referral_code: str
    referred_by_used: bool
    dinecash_balance: float
    current_streak: int
    longest_streak: int
    streak_target: int
    next_streak_bonus: float
    reward_history: List[RewardTransactionOut]
    student_bundles: List[StudentBundleOut]
    simulation_notice: str


class ApplyReferralRequest(BaseModel):
    referral_code: str = Field(min_length=3, max_length=32)


class RecordStreakOrderRequest(BaseModel):
    order_code: Optional[str] = None


class DineoutFriendSplit(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    share_weight: float = Field(default=1.0, gt=0, le=10)


class CreateDineoutGroupRequest(BaseModel):
    restaurant_id: str = Field(min_length=1)
    title: str = Field(min_length=2, max_length=120)
    outing_time_label: str = Field(default="Saturday · 8:00 PM", min_length=2, max_length=64)
    friends: List[DineoutFriendSplit] = Field(min_length=4, max_length=6)
    estimated_bill: float = Field(gt=0, le=50000)
    use_dinecash: float = Field(default=0.0, ge=0)


class FriendBillBreakdown(BaseModel):
    name: str
    share_weight: float
    amount_due: float


class DineoutGroupOut(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str
    title: str
    outing_time_label: str
    group_size: int
    estimated_bill: float
    group_discount_amount: float
    dinecash_applied: float
    net_payable_bill: float
    per_person_cost: float
    split_breakdown: List[FriendBillBreakdown]
    invite_code: str
    invite_share_text: str
    status: str
    created_at: datetime
