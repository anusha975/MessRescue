from datetime import date, datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth_models import Hostel, HostelMember, Order, Restaurant, User, UserRoleAssignment
from app.models.batch_models import BatchOrderRecord, PooledBatchRecord
from app.models.prediction_models import SkipPredictionRecord
from app.models.retention_models import PassSubscriptionRecord, RewardTransactionRecord


async def seed_demo_analytics_records(db: AsyncSession) -> dict:
    """
    Idempotently seed 28 days of realistic demo records (is_demo=True) across
    test and control hostels for local Swiggy Operations Dashboard verification.
    """
    existing = (await db.execute(select(Hostel.id).where(Hostel.id == "h-test-nilgiri"))).scalar_one_or_none()
    if existing is not None:
        return {"seeded": False, "message": "Demo analytics records already exist."}

    now = datetime.now(timezone.utc)
    today = now.date()

    hostels = [
        Hostel(id="h-test-nilgiri", name="Nilgiri Hostel (Test Cohort)", code="NLG-TEST", student_capacity=480, pilot_cohort="test", is_demo=True),
        Hostel(id="h-test-sahyadri", name="Sahyadri Residency (Test Cohort)", code="SHY-TEST", student_capacity=360, pilot_cohort="test", is_demo=True),
        Hostel(id="h-ctrl-vindhya", name="Vindhya Towers (Control Cohort)", code="VND-CTRL", student_capacity=320, pilot_cohort="control", is_demo=True),
    ]
    db.add_all(hostels)

    restaurants = [
        Restaurant(id="r-deccan", name="Deccan Handi & Biryani", cuisines=["Hyderabadi"], avg_prep_mins=17, base_solo_delivery_fee=49.0, is_demo=True),
        Restaurant(id="r-wok", name="Wok & Roll Express", cuisines=["Pan-Asian"], avg_prep_mins=14, base_solo_delivery_fee=45.0, is_demo=True),
        Restaurant(id="r-tandoor", name="Dilli Tandoor & Thali Co.", cuisines=["North Indian"], avg_prep_mins=19, base_solo_delivery_fee=52.0, is_demo=True),
    ]
    db.add_all(restaurants)

    # Seed 20 demo students (14 in Test hostels, 6 in Control hostel)
    demo_students = []
    for idx in range(1, 21):
        uid = f"demo-stu-{idx:02d}"
        h_id = "h-test-nilgiri" if idx <= 9 else ("h-test-sahyadri" if idx <= 14 else "h-ctrl-vindhya")
        demo_students.append(
            User(id=uid, email=f"stu{idx:02d}@demo.campus", full_name=f"Demo Student {idx}", active_role="student", is_demo=True)
        )
        db.add(UserRoleAssignment(user_id=uid, role="student", hostel_id=h_id, is_primary=True))
        db.add(HostelMember(hostel_id=h_id, user_id=uid, room_number=f"R-{100+idx}", member_role="student"))
    db.add_all(demo_students)

    # 6 Pass subscribers out of 20 students -> 30% pass conversion
    for idx in range(1, 7):
        db.add(
            PassSubscriptionRecord(
                user_id=f"demo-stu-{idx:02d}",
                plan_type="monthly" if idx % 2 == 0 else "weekly",
                price_paid=99.0 if idx % 2 == 0 else 29.0,
                status="active",
                expires_at=now + timedelta(days=20),
            )
        )
        db.add(
            RewardTransactionRecord(
                user_id=f"demo-stu-{idx:02d}",
                amount=30.0,
                tx_type="credit",
                source="referral",
                description="Demo referral subsidy",
                is_simulated=True,
            )
        )

    # Seed batches across last 4 weeks
    batch_specs = [
        ("b-demo-1", "r-deccan", "h-test-nilgiri", today - timedelta(days=24), "dinner", "Confirmed", 18, 20, 12.0, 22, 16),
        ("b-demo-2", "r-wok", "h-test-nilgiri", today - timedelta(days=17), "dinner", "Confirmed", 14, 20, 12.0, 26, 14),
        ("b-demo-3", "r-tandoor", "h-test-sahyadri", today - timedelta(days=10), "lunch", "Confirmed", 12, 20, 12.0, 29, 18),
        ("b-demo-4", "r-wok", "h-test-sahyadri", today - timedelta(days=6), "evening_snacks", "Failed", 3, 20, 45.0, 40, 15),
        ("b-demo-5", "r-deccan", "h-test-nilgiri", today, "dinner", "Filling", 16, 20, 12.0, 19, 17),
    ]
    for bid, rid, hid, mdate, slot, st, cnt, target, fee, fill_m, prep_m in batch_specs:
        db.add(
            PooledBatchRecord(
                id=bid,
                restaurant_id=rid,
                hostel_id=hid,
                meal_date=mdate,
                meal_slot=slot,
                delivery_slot="8:00 PM",
                status=st,
                current_order_count=cnt,
                target_orders=target,
                max_capacity=35,
                base_solo_fee=49.0,
                current_fee_per_order=fee,
                cutoff_at=now + timedelta(minutes=30),
                fill_duration_mins=fill_m,
                actual_prep_mins=prep_m,
                is_demo=True,
            )
        )

    # Seed pooled orders across weeks 1-4 for repeat rate, peak hours, and test-cohort retention
    order_seq = 1
    for b_idx, (bid, rid, hid, mdate, _slot, st, _cnt, _t, fee, _fm, _pm) in enumerate(batch_specs):
        students_in_week = range(1, 13 - b_idx) if b_idx < 4 else range(1, 11)
        for s_idx in students_in_week:
            created_dt = datetime.combine(mdate, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=19 + (s_idx % 3))
            db.add(
                BatchOrderRecord(
                    id=f"bo-demo-{order_seq}",
                    batch_id=bid,
                    student_id=f"demo-stu-{s_idx:02d}",
                    restaurant_id=rid,
                    hostel_id=hid,
                    items=[{"dish_id": "d1", "dish_name": "Campus Combo", "restaurant_id": rid, "quantity": 1, "unit_price": 199.0}],
                    subtotal=199.0,
                    delivery_fee=fee,
                    status="cancelled" if (s_idx == 10 and b_idx == 1) else ("confirmed" if st == "Confirmed" else "active"),
                    fulfillment_mode="cancelled" if (s_idx == 10 and b_idx == 1) else "pooled_batch",
                    created_at=created_dt,
                )
            )
            order_seq += 1

    # Control hostel solo orders (lower retention over weeks 1-4, higher cost per delivery ₹49)
    for w_idx in range(4):
        mdate = today - timedelta(days=24 - w_idx * 7)
        active_ctrl = range(15, 20 - w_idx)
        for s_idx in active_ctrl:
            db.add(
                Order(
                    id=f"ctrl-ord-{w_idx}-{s_idx}",
                    order_code=f"CTRL-{w_idx}{s_idx}",
                    student_id=f"demo-stu-{s_idx:02d}",
                    hostel_id="h-ctrl-vindhya",
                    restaurant_id="r-deccan",
                    subtotal=210.0,
                    delivery_fee=49.0,
                    status="delivered",
                    is_demo=True,
                    created_at=datetime.combine(mdate, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=20),
                )
            )

    # Seed skip predictions
    for day_name, slot, prob, dem, risk in [
        ("Monday", "dinner", 0.78, 35, "High"),
        ("Wednesday", "dinner", 0.81, 42, "High"),
        ("Friday", "lunch", 0.72, 28, "High"),
        ("Tuesday", "dinner", 0.22, 8, "Low"),
    ]:
        db.add(
            SkipPredictionRecord(
                hostel_id="h-test-nilgiri",
                meal_label=f"{day_name} {slot.title()}",
                day_of_week=day_name,
                meal_slot=slot,
                menu_items=["Lauki Chana Dal", "Rice"],
                skip_probability=prob,
                risk_level=risk,
                predicted_demand=dem,
                recommended_batch_opening_time="5:45 PM",
                recommendation="Open backup meal batch" if risk == "High" else "No backup batch needed",
                model_name="Logistic Regression",
                model_version="v1.0-baseline",
                is_demo_baseline=True,
                created_at=now - timedelta(days=1),
            )
        )

    await db.commit()
    return {"seeded": True, "message": "Demo analytics records seeded."}
