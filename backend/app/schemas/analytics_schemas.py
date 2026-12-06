from datetime import date
from typing import List, Optional
from pydantic import BaseModel


class OpsOverviewMetrics(BaseModel):
    total_active_hostels: int
    registered_students: int
    total_pooled_orders: int
    active_batches: int
    avg_batch_fill_rate_pct: float
    delivery_cost_per_order: float


class HostelForecastItem(BaseModel):
    hostel_id: str
    hostel_name: str
    predicted_demand: int
    observed_orders: int


class MealForecastItem(BaseModel):
    meal_slot: str
    predicted_demand: int
    observed_orders: int
    avg_skip_probability: float


class PeakHourItem(BaseModel):
    hour_label: str
    order_count: int


class WeeklyDemandTrendItem(BaseModel):
    day_label: str
    predicted_demand: int
    actual_orders: int


class HighRiskMealItem(BaseModel):
    meal: str
    hostel_id: str
    skip_probability: float
    predicted_demand: int
    recommendation: str


class DemandForecastingSection(BaseModel):
    is_forecast_label: str
    by_hostel: List[HostelForecastItem]
    by_meal: List[MealForecastItem]
    peak_ordering_hours: List[PeakHourItem]
    weekly_trends: List[WeeklyDemandTrendItem]
    high_skip_risk_meals: List[HighRiskMealItem]


class BatchAnalyticsSection(BaseModel):
    open_batches: int
    completed_batches: int
    failed_batches: int
    avg_pool_fill_time_mins: float
    avg_orders_per_batch: float


class RestaurantPartnerMetric(BaseModel):
    restaurant_id: str
    restaurant_name: str
    avg_prep_time_mins: float
    order_volume: int
    cancelled_orders: int
    cancellation_rate_pct: float
    batch_completion_rate_pct: float


class RestaurantAnalyticsSection(BaseModel):
    partners: List[RestaurantPartnerMetric]


class FinancialAnalyticsSection(BaseModel):
    solo_delivery_cost_total: float
    pooled_delivery_cost_total: float
    student_savings_total: float
    subsidy_expenditure_total: float
    pass_conversion_pct: float
    repeat_order_rate_pct: float


class PilotCohortSummary(BaseModel):
    cohort: str  # test | control
    hostels_count: int
    total_orders: int
    cost_per_delivery: float


class PilotRetentionPoint(BaseModel):
    week: str
    test_retention_pct: float
    control_retention_pct: float


class PilotPerformanceSection(BaseModel):
    test_cohort: PilotCohortSummary
    control_cohort: PilotCohortSummary
    incremental_orders: int
    cost_reduction_per_delivery: float
    four_week_retention: List[PilotRetentionPoint]


class FilterOption(BaseModel):
    id: str
    name: str


class OpsDashboardResponse(BaseModel):
    contains_demo_data: bool
    data_source_note: str
    filters_applied: dict
    available_hostels: List[FilterOption]
    available_restaurants: List[FilterOption]
    overview: OpsOverviewMetrics
    demand_forecasting: DemandForecastingSection
    batch_analytics: BatchAnalyticsSection
    restaurant_analytics: RestaurantAnalyticsSection
    financial_analytics: FinancialAnalyticsSection
    pilot_performance: PilotPerformanceSection
