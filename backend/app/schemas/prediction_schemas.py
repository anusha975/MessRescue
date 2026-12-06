from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

DayName = Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MealType = Literal["breakfast", "lunch", "evening_snacks", "dinner"]
WeatherType = Literal["clear", "rainy", "hot", "pleasant"]
RiskLevel = Literal["Low", "Medium", "High"]


class SkipRiskPredictRequest(BaseModel):
    hostel_id: str = Field(default="hostel-nilgiri")
    hostel_capacity: int = Field(default=480, ge=20, le=5000)
    day_of_week: DayName = "Monday"
    meal_type: MealType = "dinner"
    menu_items: List[str] = Field(min_length=1)
    previous_meal_rating: float = Field(default=3.0, ge=1.0, le=5.0)
    historical_skip_count: int = Field(default=120, ge=0)
    student_preference_match: float = Field(default=0.55, ge=0.0, le=1.0)
    weather: Optional[WeatherType] = "clear"
    historical_backup_orders: int = Field(default=28, ge=0)


class SkipRiskPredictResponse(BaseModel):
    prediction_id: str
    meal: str
    skip_probability: float
    risk_level: RiskLevel
    predicted_demand: int
    recommended_batch_opening_time: str
    recommendation: str
    model_name: str
    model_version: str
    is_demo_baseline: bool
    top_factors: List[str]


class PredictionHistoryItem(BaseModel):
    id: str
    hostel_id: str
    meal: str
    day_of_week: str
    meal_type: str
    menu_items: List[str]
    skip_probability: float
    risk_level: RiskLevel
    predicted_demand: int
    actual_skip_count: Optional[int] = None
    actual_backup_orders: Optional[int] = None
    recommended_batch_opening_time: str
    recommendation: str
    model_name: str
    is_demo_baseline: bool
    created_at: datetime


class RecordActualDemandRequest(BaseModel):
    actual_skip_count: int = Field(ge=0)
    actual_backup_orders: int = Field(ge=0)


class ModelEvaluationEntry(BaseModel):
    model_name: str
    precision: float
    recall: float
    f1_score: float
    roc_auc: float
    confusion_matrix: List[List[int]]


class ModelEvaluationReportOut(BaseModel):
    selected_model: str
    dataset_source: str
    is_demo_baseline: bool
    leakage_guard: str
    train_cutoff_date: str
    train_samples: int
    test_samples: int
    positive_rate_test: float
    models: List[ModelEvaluationEntry]
