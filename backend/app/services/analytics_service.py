import csv
import io
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Set
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth_models import Hostel, HostelMember, Order, Restaurant
from app.models.batch_models import BatchOrderRecord, PooledBatchRecord
from app.models.prediction_models import SkipPredictionRecord
from app.models.retention_models import PassSubscriptionRecord, RewardTransactionRecord
from app.schemas.analytics_schemas import (
    BatchAnalyticsSection,
    DemandForecastingSection,
    FilterOption,
    FinancialAnalyticsSection,
    HighRiskMealItem,
    HostelForecastItem,
    MealForecastItem,
    OpsDashboardResponse,
    OpsOverviewMetrics,
    PeakHourItem,
    PilotCohortSummary,
    PilotPerformanceSection,
    PilotRetentionPoint,
    RestaurantAnalyticsSection,
    RestaurantPartnerMetric,
    WeeklyDemandTrendItem,
)
from app.services.batch_service import as_utc

DAY_ORDER = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _in_date_range(dt: date, date_from: Optional[date], date_to: Optional[date]) -> bool:
    if date_from and dt < date_from:
        return False
    if date_to and dt > date_to:
        return False
    return True


async def compute_ops_dashboard(
    db: AsyncSession,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    hostel_id: Optional[str] = None,
    restaurant_id: Optional[str] = None,
) -> OpsDashboardResponse:
    all_hostels = list((await db.execute(select(Hostel).order_by(Hostel.name))).scalars().all())
    all_restaurants = list(
        (await db.execute(select(Restaurant).order_by(Restaurant.name))).scalars().all()
    )

    hostels = [h for h in all_hostels if not hostel_id or h.id == hostel_id]
    restaurants = [r for r in all_restaurants if not restaurant_id or r.id == restaurant_id]
    hostel_map: Dict[str, Hostel] = {h.id: h for h in all_hostels}
    rest_map: Dict[str, Restaurant] = {r.id: r for r in all_restaurants}

    # Hostel members (registered students)
    mem_stmt = select(HostelMember).where(HostelMember.member_role == "student")
    if hostel_id:
        mem_stmt = mem_stmt.where(HostelMember.hostel_id == hostel_id)
    members = list((await db.execute(mem_stmt)).scalars().all())

    # Batches (filtered)
    batch_stmt = select(PooledBatchRecord)
    if hostel_id:
        batch_stmt = batch_stmt.where(PooledBatchRecord.hostel_id == hostel_id)
    if restaurant_id:
        batch_stmt = batch_stmt.where(PooledBatchRecord.restaurant_id == restaurant_id)
    all_batches = list((await db.execute(batch_stmt)).scalars().all())
    batches = [b for b in all_batches if _in_date_range(b.meal_date, date_from, date_to)]
    batch_map: Dict[str, PooledBatchRecord] = {b.id: b for b in batches}

    # Pooled Batch Orders (filtered)
    bo_stmt = select(BatchOrderRecord)
    if hostel_id:
        bo_stmt = bo_stmt.where(BatchOrderRecord.hostel_id == hostel_id)
    if restaurant_id:
        bo_stmt = bo_stmt.where(BatchOrderRecord.restaurant_id == restaurant_id)
    all_bo = list((await db.execute(bo_stmt)).scalars().all())
    batch_orders = [
        o
        for o in all_bo
        if (o.batch_id in batch_map)
        or (
            not date_from
            and not date_to
            and o.batch_id is not None
        )
    ]
    if date_from or date_to:
        batch_orders = [
            o
            for o in all_bo
            if _in_date_range(
                batch_map[o.batch_id].meal_date if o.batch_id in batch_map else as_utc(o.created_at).date(),
                date_from,
                date_to,
            )
        ]

    active_pooled_orders = [o for o in batch_orders if o.status != "cancelled"]

    # Solo / Control orders from orders table
    solo_stmt = select(Order)
    if hostel_id:
        solo_stmt = solo_stmt.where(Order.hostel_id == hostel_id)
    if restaurant_id:
        solo_stmt = solo_stmt.where(Order.restaurant_id == restaurant_id)
    all_solo_orders = list((await db.execute(solo_stmt)).scalars().all())
    solo_orders = [
        o
        for o in all_solo_orders
        if _in_date_range(as_utc(o.created_at).date(), date_from, date_to)
    ]

    # Skip Predictions
    pred_stmt = select(SkipPredictionRecord)
    if hostel_id:
        pred_stmt = pred_stmt.where(SkipPredictionRecord.hostel_id == hostel_id)
    all_preds = list((await db.execute(pred_stmt)).scalars().all())
    preds = [
        p for p in all_preds if _in_date_range(as_utc(p.created_at).date(), date_from, date_to)
    ]

    # Pass subscriptions & reward expenditures
    subs = list((await db.execute(select(PassSubscriptionRecord))).scalars().all())
    active_sub_users: Set[str] = {
        s.user_id for s in subs if s.status == "active"
    }
    rewards = list((await db.execute(select(RewardTransactionRecord))).scalars().all())
    reward_credits = sum(
        r.amount
        for r in rewards
        if r.tx_type == "credit" and _in_date_range(as_utc(r.created_at).date(), date_from, date_to)
    )

    contains_demo = any(
        [
            any(h.is_demo for h in hostels),
            any(b.is_demo for b in batches),
            any(p.is_demo_baseline for p in preds),
        ]
    )

    # 1. OVERVIEW
    open_batches = [b for b in batches if b.status == "Filling"]
    fill_rates = [
        min(100.0, (b.current_order_count / max(1, b.target_orders)) * 100.0)
        for b in batches
    ]
    avg_fill_rate = round(sum(fill_rates) / len(fill_rates), 1) if fill_rates else 0.0
    total_delivery_fee_paid = sum(o.delivery_fee for o in active_pooled_orders)
    delivery_cost_per_order = (
        round(total_delivery_fee_paid / len(active_pooled_orders), 2)
        if active_pooled_orders
        else 0.0
    )

    overview = OpsOverviewMetrics(
        total_active_hostels=len(hostels),
        registered_students=len(members),
        total_pooled_orders=len(active_pooled_orders),
        active_batches=len(open_batches),
        avg_batch_fill_rate_pct=avg_fill_rate,
        delivery_cost_per_order=delivery_cost_per_order,
    )

    # 2. DEMAND FORECASTING (Forecast vs Observed)
    pred_by_hostel: Dict[str, int] = {}
    obs_by_hostel: Dict[str, int] = {}
    for p in preds:
        pred_by_hostel[p.hostel_id] = pred_by_hostel.get(p.hostel_id, 0) + p.predicted_demand
    for o in active_pooled_orders:
        obs_by_hostel[o.hostel_id] = obs_by_hostel.get(o.hostel_id, 0) + 1

    by_hostel = [
        HostelForecastItem(
            hostel_id=h.id,
            hostel_name=h.name,
            predicted_demand=pred_by_hostel.get(h.id, 0),
            observed_orders=obs_by_hostel.get(h.id, 0),
        )
        for h in hostels
    ]

    pred_by_meal: Dict[str, List[SkipPredictionRecord]] = {}
    obs_by_meal: Dict[str, int] = {}
    for p in preds:
        pred_by_meal.setdefault(p.meal_slot, []).append(p)
    for o in active_pooled_orders:
        slot = batch_map[o.batch_id].meal_slot if o.batch_id in batch_map else "dinner"
        obs_by_meal[slot] = obs_by_meal.get(slot, 0) + 1

    meal_keys = sorted(set(list(pred_by_meal.keys()) + list(obs_by_meal.keys())))
    by_meal = [
        MealForecastItem(
            meal_slot=slot,
            predicted_demand=sum(p.predicted_demand for p in pred_by_meal.get(slot, [])),
            observed_orders=obs_by_meal.get(slot, 0),
            avg_skip_probability=(
                round(
                    sum(p.skip_probability for p in pred_by_meal[slot]) / len(pred_by_meal[slot]),
                    3,
                )
                if pred_by_meal.get(slot)
                else 0.0
            ),
        )
        for slot in meal_keys
    ]

    hour_counts: Dict[int, int] = {}
    for o in active_pooled_orders:
        hr = as_utc(o.created_at).hour
        hour_counts[hr] = hour_counts.get(hr, 0) + 1
    peak_hours = [
        PeakHourItem(
            hour_label=f"{((hr - 1) % 12) + 1}:00 {'AM' if hr < 12 else 'PM'}",
            order_count=cnt,
        )
        for hr, cnt in sorted(hour_counts.items())
    ]

    day_pred: Dict[str, int] = {d: 0 for d in DAY_ORDER}
    day_obs: Dict[str, int] = {d: 0 for d in DAY_ORDER}
    for p in preds:
        short = p.day_of_week[:3]
        if short in day_pred:
            day_pred[short] += p.predicted_demand
    for o in active_pooled_orders:
        dt = batch_map[o.batch_id].meal_date if o.batch_id in batch_map else as_utc(o.created_at).date()
        short = DAY_ORDER[dt.weekday()]
        day_obs[short] += 1

    weekly_trends = [
        WeeklyDemandTrendItem(
            day_label=d,
            predicted_demand=day_pred[d],
            actual_orders=day_obs[d],
        )
        for d in DAY_ORDER
    ]

    high_risk_meals = [
        HighRiskMealItem(
            meal=p.meal_label,
            hostel_id=p.hostel_id,
            skip_probability=p.skip_probability,
            predicted_demand=p.predicted_demand,
            recommendation=p.recommendation,
        )
        for p in sorted(
            [x for x in preds if x.risk_level == "High"],
            key=lambda x: x.skip_probability,
            reverse=True,
        )[:6]
    ]

    demand_forecasting = DemandForecastingSection(
        is_forecast_label="Forecasts from ML skip_predictions are displayed separately from observed DB orders.",
        by_hostel=by_hostel,
        by_meal=by_meal,
        peak_ordering_hours=peak_hours,
        weekly_trends=weekly_trends,
        high_skip_risk_meals=high_risk_meals,
    )

    # 3. BATCH ANALYTICS
    completed_batches = [b for b in batches if b.status == "Confirmed"]
    failed_batches = [b for b in batches if b.status == "Failed"]
    fill_times = [b.fill_duration_mins for b in batches if b.fill_duration_mins is not None]
    avg_fill_time = round(sum(fill_times) / len(fill_times), 1) if fill_times else 0.0
    avg_orders_per_batch = (
        round(sum(b.current_order_count for b in batches) / len(batches), 1)
        if batches
        else 0.0
    )

    batch_analytics = BatchAnalyticsSection(
        open_batches=len(open_batches),
        completed_batches=len(completed_batches),
        failed_batches=len(failed_batches),
        avg_pool_fill_time_mins=avg_fill_time,
        avg_orders_per_batch=avg_orders_per_batch,
    )

    # 4. RESTAURANT ANALYTICS
    partner_metrics: List[RestaurantPartnerMetric] = []
    for rest in restaurants:
        r_batches = [b for b in batches if b.restaurant_id == rest.id]
        r_orders = [o for o in batch_orders if o.restaurant_id == rest.id]
        r_active = [o for o in r_orders if o.status != "cancelled"]
        r_cancelled = [o for o in r_orders if o.status == "cancelled"]

        prep_samples = [b.actual_prep_mins for b in r_batches if b.actual_prep_mins is not None]
        avg_prep = (
            round(sum(prep_samples) / len(prep_samples), 1)
            if prep_samples
            else float(rest.avg_prep_mins)
        )
        total_r_ord = len(r_orders)
        cancel_rate = round((len(r_cancelled) / total_r_ord) * 100.0, 1) if total_r_ord else 0.0

        r_conf = sum(1 for b in r_batches if b.status == "Confirmed")
        r_fail = sum(1 for b in r_batches if b.status == "Failed")
        comp_rate = (
            round((r_conf / (r_conf + r_fail)) * 100.0, 1)
            if (r_conf + r_fail) > 0
            else 100.0
        )

        partner_metrics.append(
            RestaurantPartnerMetric(
                restaurant_id=rest.id,
                restaurant_name=rest.name,
                avg_prep_time_mins=avg_prep,
                order_volume=len(r_active),
                cancelled_orders=len(r_cancelled),
                cancellation_rate_pct=cancel_rate,
                batch_completion_rate_pct=comp_rate,
            )
        )

    restaurant_analytics = RestaurantAnalyticsSection(partners=partner_metrics)

    # 5. FINANCIAL ANALYTICS
    solo_equiv_total = round(
        sum(
            batch_map[o.batch_id].base_solo_fee if o.batch_id in batch_map else 40.0
            for o in active_pooled_orders
        ),
        2,
    )
    pooled_total = round(sum(o.delivery_fee for o in active_pooled_orders), 2)
    student_savings_total = round(max(0.0, solo_equiv_total - pooled_total), 2)

    orders_per_student: Dict[str, int] = {}
    for o in active_pooled_orders:
        orders_per_student[o.student_id] = orders_per_student.get(o.student_id, 0) + 1
    unique_orderers = len(orders_per_student)
    repeat_orderers = sum(1 for cnt in orders_per_student.values() if cnt >= 2)
    repeat_rate = round((repeat_orderers / unique_orderers) * 100.0, 1) if unique_orderers else 0.0

    student_ids_in_scope = {m.user_id for m in members}
    pass_holders_in_scope = len(active_sub_users & student_ids_in_scope) if student_ids_in_scope else len(active_sub_users)
    pass_conv = (
        round((pass_holders_in_scope / len(members)) * 100.0, 1)
        if members
        else 0.0
    )

    financial_analytics = FinancialAnalyticsSection(
        solo_delivery_cost_total=solo_equiv_total,
        pooled_delivery_cost_total=pooled_total,
        student_savings_total=student_savings_total,
        subsidy_expenditure_total=round(reward_credits, 2),
        pass_conversion_pct=pass_conv,
        repeat_order_rate_pct=repeat_rate,
    )

    # 6. PILOT PERFORMANCE (Test Hostel vs Control Hostel)
    test_hostel_ids = {h.id for h in all_hostels if h.pilot_cohort == "test"}
    control_hostel_ids = {h.id for h in all_hostels if h.pilot_cohort == "control"}

    test_pooled = [o for o in active_pooled_orders if o.hostel_id in test_hostel_ids]
    test_solo = [o for o in solo_orders if o.hostel_id in test_hostel_ids and o.status != "cancelled"]
    control_pooled = [o for o in active_pooled_orders if o.hostel_id in control_hostel_ids]
    control_solo = [o for o in solo_orders if o.hostel_id in control_hostel_ids and o.status != "cancelled"]

    test_total_orders = len(test_pooled) + len(test_solo)
    test_total_cost = sum(o.delivery_fee for o in test_pooled) + sum(o.delivery_fee for o in test_solo)
    test_cpd = round(test_total_cost / test_total_orders, 2) if test_total_orders else 0.0

    control_total_orders = len(control_pooled) + len(control_solo)
    control_total_cost = sum(o.delivery_fee for o in control_pooled) + sum(o.delivery_fee for o in control_solo)
    control_cpd = round(control_total_cost / control_total_orders, 2) if control_total_orders else 0.0

    # Four-week retention computed from DB order timestamps across 4 weekly buckets
    anchor_date = date_to or max(
        [b.meal_date for b in batches] + [as_utc(o.created_at).date() for o in solo_orders] + [datetime.now(timezone.utc).date()]
    )
    w1_start = anchor_date - timedelta(days=27)

    def cohort_weekly_retention(target_hostels: Set[str]) -> List[float]:
        cohort_students = {m.user_id for m in members if m.hostel_id in target_hostels}
        if not cohort_students:
            cohort_students = {
                o.student_id for o in (all_bo + all_solo_orders) if o.hostel_id in target_hostels
            }
        denom = max(1, len(cohort_students))
        week_sets: List[Set[str]] = [set(), set(), set(), set()]
        for o in all_bo:
            if o.status == "cancelled" or o.hostel_id not in target_hostels:
                continue
            dt = batch_map[o.batch_id].meal_date if o.batch_id in batch_map else as_utc(o.created_at).date()
            w_idx = (dt - w1_start).days // 7
            if 0 <= w_idx < 4:
                week_sets[w_idx].add(o.student_id)
        for o in all_solo_orders:
            if o.status == "cancelled" or o.hostel_id not in target_hostels:
                continue
            dt = as_utc(o.created_at).date()
            w_idx = (dt - w1_start).days // 7
            if 0 <= w_idx < 4:
                week_sets[w_idx].add(o.student_id)
        return [round((len(ws) / denom) * 100.0, 1) for ws in week_sets]

    test_ret = cohort_weekly_retention(test_hostel_ids)
    ctrl_ret = cohort_weekly_retention(control_hostel_ids)

    pilot_performance = PilotPerformanceSection(
        test_cohort=PilotCohortSummary(
            cohort="test",
            hostels_count=len(test_hostel_ids),
            total_orders=test_total_orders,
            cost_per_delivery=test_cpd,
        ),
        control_cohort=PilotCohortSummary(
            cohort="control",
            hostels_count=len(control_hostel_ids),
            total_orders=control_total_orders,
            cost_per_delivery=control_cpd,
        ),
        incremental_orders=test_total_orders - control_total_orders,
        cost_reduction_per_delivery=round(control_cpd - test_cpd, 2),
        four_week_retention=[
            PilotRetentionPoint(
                week=f"Week {i + 1}",
                test_retention_pct=test_ret[i],
                control_retention_pct=ctrl_ret[i],
            )
            for i in range(4)
        ],
    )

    return OpsDashboardResponse(
        contains_demo_data=contains_demo,
        data_source_note=(
            "Aggregated directly from PostgreSQL/SQLite records (demo-seeded records tagged is_demo=true). "
            "Forecasts are clearly separated from actual observed orders."
        ),
        filters_applied={
            "date_from": str(date_from) if date_from else None,
            "date_to": str(date_to) if date_to else None,
            "hostel_id": hostel_id,
            "restaurant_id": restaurant_id,
        },
        available_hostels=[FilterOption(id=h.id, name=h.name) for h in all_hostels],
        available_restaurants=[FilterOption(id=r.id, name=r.name) for r in all_restaurants],
        overview=overview,
        demand_forecasting=demand_forecasting,
        batch_analytics=batch_analytics,
        restaurant_analytics=restaurant_analytics,
        financial_analytics=financial_analytics,
        pilot_performance=pilot_performance,
    )


def build_ops_csv_report(dashboard: OpsDashboardResponse) -> str:
    """Export all 6 dashboard sections into a downloadable CSV report."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    writer.writerow(["Section", "Metric / Entity", "Category / Type", "Value", "Notes"])
    writer.writerow(["Meta", "Contains Demo Data", "Flag", str(dashboard.contains_demo_data), dashboard.data_source_note])

    ov = dashboard.overview
    writer.writerow(["Overview", "Total Active Hostels", "Actual", ov.total_active_hostels, ""])
    writer.writerow(["Overview", "Registered Students", "Actual", ov.registered_students, ""])
    writer.writerow(["Overview", "Total Pooled Orders", "Actual", ov.total_pooled_orders, ""])
    writer.writerow(["Overview", "Active Batches", "Actual", ov.active_batches, ""])
    writer.writerow(["Overview", "Average Batch Fill Rate (%)", "Actual", ov.avg_batch_fill_rate_pct, ""])
    writer.writerow(["Overview", "Delivery Cost Per Order (INR)", "Actual", ov.delivery_cost_per_order, ""])

    for h in dashboard.demand_forecasting.by_hostel:
        writer.writerow(["Demand Forecasting", h.hostel_name, "Predicted Demand", h.predicted_demand, "ML Forecast"])
        writer.writerow(["Demand Forecasting", h.hostel_name, "Observed Orders", h.observed_orders, "Actual DB Orders"])

    ba = dashboard.batch_analytics
    writer.writerow(["Batch Analytics", "Open Batches", "Actual", ba.open_batches, ""])
    writer.writerow(["Batch Analytics", "Completed Batches", "Actual", ba.completed_batches, ""])
    writer.writerow(["Batch Analytics", "Failed Batches", "Actual", ba.failed_batches, ""])
    writer.writerow(["Batch Analytics", "Avg Pool Fill Time (mins)", "Actual", ba.avg_pool_fill_time_mins, ""])
    writer.writerow(["Batch Analytics", "Avg Orders Per Batch", "Actual", ba.avg_orders_per_batch, ""])

    for r in dashboard.restaurant_analytics.partners:
        writer.writerow([
            "Restaurant Analytics",
            r.restaurant_name,
            "Volume / Prep / Cancel%",
            f"{r.order_volume} orders / {r.avg_prep_time_mins}m / {r.cancellation_rate_pct}%",
            f"Completion {r.batch_completion_rate_pct}%",
        ])

    fin = dashboard.financial_analytics
    writer.writerow(["Financial Analytics", "Solo Delivery Equivalent (INR)", "Actual Comparison", fin.solo_delivery_cost_total, ""])
    writer.writerow(["Financial Analytics", "Pooled Delivery Total (INR)", "Actual", fin.pooled_delivery_cost_total, ""])
    writer.writerow(["Financial Analytics", "Student Savings (INR)", "Actual", fin.student_savings_total, ""])
    writer.writerow(["Financial Analytics", "Subsidy Expenditure (INR)", "Actual", fin.subsidy_expenditure_total, ""])
    writer.writerow(["Financial Analytics", "Pass Conversion (%)", "Actual", fin.pass_conversion_pct, ""])
    writer.writerow(["Financial Analytics", "Repeat Order Rate (%)", "Actual", fin.repeat_order_rate_pct, ""])

    pp = dashboard.pilot_performance
    writer.writerow(["Pilot Performance", "Test Cohort Orders / Cost Per Delivery", "Test", f"{pp.test_cohort.total_orders} / INR {pp.test_cohort.cost_per_delivery}", ""])
    writer.writerow(["Pilot Performance", "Control Cohort Orders / Cost Per Delivery", "Control", f"{pp.control_cohort.total_orders} / INR {pp.control_cohort.cost_per_delivery}", ""])
    writer.writerow(["Pilot Performance", "Incremental Orders", "Pilot Lift", pp.incremental_orders, ""])
    writer.writerow(["Pilot Performance", "Cost Reduction Per Delivery (INR)", "Pilot Lift", pp.cost_reduction_per_delivery, ""])

    for w in pp.four_week_retention:
        writer.writerow(["Pilot 4-Week Retention", w.week, "Test vs Control (%)", f"{w.test_retention_pct}% vs {w.control_retention_pct}%", ""])

    return buf.getvalue()
