from datetime import date, datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

MealCategory = Literal["vegetarian", "non_vegetarian"]
MealSlotName = Literal["breakfast", "lunch", "evening_snacks", "dinner"]
DayName = Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

CANONICAL_DAYS: List[DayName] = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]

CANONICAL_SLOTS: List[MealSlotName] = [
    "breakfast",
    "lunch",
    "evening_snacks",
    "dinner",
]


class MealSlotEntry(BaseModel):
    items: List[str] = Field(default_factory=list)
    category: MealCategory = "vegetarian"
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)


class DayMenuStructured(BaseModel):
    day: DayName
    breakfast: Optional[MealSlotEntry] = None
    lunch: Optional[MealSlotEntry] = None
    evening_snacks: Optional[MealSlotEntry] = None
    dinner: Optional[MealSlotEntry] = None


class ValidationIssueOut(BaseModel):
    code: str
    severity: Literal["error", "warning"]
    day: Optional[str] = None
    meal_slot: Optional[str] = None
    message: str


class ValidationReportOut(BaseModel):
    is_valid: bool
    has_errors: bool
    missing_days: List[str] = []
    duplicate_dishes: List[str] = []
    category_mismatches: List[str] = []
    issues: List[ValidationIssueOut] = []


class MenuExtractionResponse(BaseModel):
    upload_id: str
    hostel_id: str
    week_start_date: date
    file_name: str
    extraction_status: Literal["extracted", "verified", "failed"]
    extractor_provider: str
    requires_verification: bool = True
    avg_confidence: float
    days: List[DayMenuStructured]
    validation_report: ValidationReportOut
    is_demo: bool = False
    created_at: datetime


class MenuValidateRequest(BaseModel):
    days: List[DayMenuStructured]


class MenuVerifyRequest(BaseModel):
    days: List[DayMenuStructured]
    allow_warnings: bool = True


class VerifiedMenuSlotOut(BaseModel):
    id: str
    day: DayName
    day_index: int
    meal_date: date
    meal_slot: MealSlotName
    items: List[str]
    category: MealCategory
    ai_confidence: float
    is_edited: bool
    extraction_status: Literal["extracted", "verified"]


class WeeklyMenuResponse(BaseModel):
    hostel_id: str
    week_start_date: Optional[date] = None
    status: str
    days: List[DayMenuStructured]
    slots: List[VerifiedMenuSlotOut]
