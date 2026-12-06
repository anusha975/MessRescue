from datetime import date, timedelta
from typing import Dict, List, Tuple
import numpy as np
import pandas as pd

HOSTEL_PROFILES: Dict[str, Dict[str, float]] = {
    "hostel-nilgiri": {"capacity": 480, "base_skip_bias": 0.04, "veg_ratio": 0.62},
    "hostel-sahyadri": {"capacity": 360, "base_skip_bias": 0.00, "veg_ratio": 0.70},
    "hostel-vindhya": {"capacity": 320, "base_skip_bias": 0.07, "veg_ratio": 0.55},
}

MENU_TEMPLATES: List[Tuple[str, float, float, float]] = [
    # (menu_items_text, base_dish_appeal_0_to_1, veg_match_score, avg_prev_rating)
    ("Lauki Chana Dal, Plain Rice, Cabbage Matar, Roti", 0.18, 0.45, 2.2),
    ("Tinda Masala, Moong Dal, Steamed Rice, Chapati", 0.22, 0.48, 2.4),
    ("Soyabean Sabzi, Turai, Masoor Dal, Rice, Roti", 0.24, 0.50, 2.5),
    ("Aloo Matar, Dal Fry, Plain Rice, Roti, Papad", 0.44, 0.62, 3.2),
    ("Kadi Pakora, Steamed Rice, Bhindi Fry, Phulka", 0.50, 0.66, 3.4),
    ("Khichdi, Aloo Chokha, Curd, Papad", 0.42, 0.60, 3.1),
    ("Rajma Masala, Jeera Rice, Aloo Gobhi, Raita", 0.78, 0.84, 4.3),
    ("Chole Bhature, Jeera Aloo, Sweet Lassi", 0.84, 0.88, 4.5),
    ("Paneer Butter Masala, Egg Curry, Pulav, Naan", 0.89, 0.86, 4.6),
    ("Chicken Biryani, Veg Biryani, Mirchi Salan, Raita", 0.92, 0.90, 4.7),
    ("Aloo Paratha, Curd, Boiled Eggs, Masala Chai", 0.80, 0.82, 4.2),
    ("Masala Dosa, Sambar, Coconut Chutney, Coffee", 0.83, 0.85, 4.4),
    ("Bread Pakora, Tamarind Chutney, Ginger Tea", 0.55, 0.65, 3.5),
    ("Poha Sev, Jalebi, Bread Omelette, Tea", 0.72, 0.76, 4.0),
]

DAYS_OF_WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MEAL_SLOTS = ["breakfast", "lunch", "evening_snacks", "dinner"]
WEATHERS = ["clear", "rainy", "hot", "pleasant"]


def generate_simulated_meal_history(
    weeks: int = 16,
    seed: int = 42,
) -> pd.DataFrame:
    """
    Generate a transparent, leakage-free simulated campus dataset (is_demo=True)
    for baseline skip-risk training & chronological evaluation when real logs are insufficient.
    """
    rng = np.random.default_rng(seed)
    start_date = date(2026, 8, 3)  # Monday
    rows = []

    for week_idx in range(weeks):
        for day_idx, day_name in enumerate(DAYS_OF_WEEK):
            meal_dt = start_date + timedelta(days=week_idx * 7 + day_idx)
            is_weekend = 1 if day_name in ("Friday", "Saturday") else 0
            weather = str(rng.choice(WEATHERS, p=[0.45, 0.20, 0.20, 0.15]))
            weather_risk = 0.08 if weather == "rainy" else (0.04 if weather == "hot" else 0.0)

            for slot_idx, meal_slot in enumerate(MEAL_SLOTS):
                for hostel_id, h_meta in HOSTEL_PROFILES.items():
                    tpl_idx = int(rng.integers(0, len(MENU_TEMPLATES)))
                    menu_text, appeal, pref_match, base_rating = MENU_TEMPLATES[tpl_idx]
                    prev_rating = float(np.clip(base_rating + rng.normal(0, 0.35), 1.0, 5.0))

                    slot_bias = 0.10 if meal_slot == "dinner" else (0.04 if meal_slot == "evening_snacks" else -0.05)
                    weekend_bias = 0.12 if (is_weekend and meal_slot in ("lunch", "dinner")) else 0.0

                    # Underlying latent skip probability
                    latent_prob = (
                        0.68
                        - 0.58 * appeal
                        - 0.06 * (prev_rating - 3.0)
                        + slot_bias
                        + weekend_bias
                        + weather_risk
                        + h_meta["base_skip_bias"]
                        + float(rng.normal(0, 0.05))
                    )
                    true_skip_rate = float(np.clip(latent_prob, 0.05, 0.95))
                    high_skip_target = int(true_skip_rate >= 0.45)

                    capacity = int(h_meta["capacity"])
                    observed_skips = int(rng.binomial(capacity, true_skip_rate))
                    observed_backup_orders = int(
                        max(0, round(observed_skips * rng.uniform(0.18, 0.32)))
                    )

                    rows.append(
                        {
                            "meal_date": meal_dt,
                            "slot_order": slot_idx,
                            "hostel_id": hostel_id,
                            "hostel_capacity": capacity,
                            "day_of_week": day_name,
                            "meal_type": meal_slot,
                            "menu_text": menu_text,
                            "student_preference_match": round(pref_match, 3),
                            "weather": weather,
                            "observed_rating": round(prev_rating, 2),
                            "observed_skip_rate": round(observed_skips / capacity, 4),
                            "observed_skip_count": observed_skips,
                            "observed_backup_orders": observed_backup_orders,
                            "high_skip_target": high_skip_target,
                            "is_demo": True,
                        }
                    )

    df = pd.DataFrame(rows).sort_values(["meal_date", "slot_order", "hostel_id"]).reset_index(drop=True)

    # Compute strictly LAGGED historical features per (hostel_id, meal_type) so future targets never leak!
    grouped = df.groupby(["hostel_id", "meal_type"], sort=False)
    df["historical_skip_rate"] = (
        grouped["observed_skip_rate"]
        .transform(lambda s: s.shift(1).expanding().mean())
        .fillna(0.38)
        .round(4)
    )
    df["historical_skip_count"] = (
        grouped["observed_skip_count"]
        .transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
        .fillna(120.0)
        .round(1)
    )
    df["previous_meal_rating"] = (
        grouped["observed_rating"]
        .transform(lambda s: s.shift(1))
        .fillna(3.3)
        .round(2)
    )
    df["historical_backup_orders"] = (
        grouped["observed_backup_orders"]
        .transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
        .fillna(24.0)
        .round(1)
    )

    return df
