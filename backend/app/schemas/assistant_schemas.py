from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

SpicePreference = Literal["mild", "medium", "spicy"]


class ExtractedFoodConstraints(BaseModel):
    max_budget: Optional[float] = Field(default=None, ge=0)
    is_veg: Optional[bool] = None
    spice_level: Optional[SpicePreference] = None
    dietary_restrictions: List[str] = Field(default_factory=list)
    deliver_before_time: Optional[str] = None  # e.g. "20:30" (24h HH:MM)
    prefer_active_batches: bool = False
    keywords: List[str] = Field(default_factory=list)


class AssistantRecommendRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    hostel_id: Optional[str] = None
    limit: int = Field(default=6, ge=1, le=20)


class GroundedFoodRecommendation(BaseModel):
    dish_id: str
    dish_name: str
    description: str
    restaurant_id: str
    restaurant_name: str
    price: float
    is_veg: bool
    spice_level: SpicePreference
    dietary_tags: List[str]
    is_available: bool
    batch_id: Optional[str] = None
    batch_status: Optional[str] = None
    delivery_slot: Optional[str] = None
    estimated_pooled_fee: Optional[float] = None
    solo_delivery_fee: float
    fee_savings: float
    can_join_batch: bool
    match_reason: str


class AssistantRecommendResponse(BaseModel):
    query: str
    hostel_id: str
    extracted_constraints: ExtractedFoodConstraints
    parser_source: Literal["gemini_llm", "deterministic_fallback"]
    fallback_used: bool
    reply_text: str
    recommendations: List[GroundedFoodRecommendation]
    total_matches: int


class AssistantHistoryItem(BaseModel):
    id: str
    query_text: str
    extracted_constraints: dict
    recommended_dish_ids: List[str]
    parser_source: str
    fallback_used: bool
    created_at: datetime
