import json
from typing import Any, Dict, List
import joblib
import pandas as pd

from app.ml.train_models import (
    ALL_FEATURE_COLUMNS,
    EVAL_ARTIFACT_PATH,
    MODEL_ARTIFACT_PATH,
    train_and_evaluate,
)
from app.schemas.prediction_schemas import RiskLevel, SkipRiskPredictRequest

BATCH_OPENING_WINDOWS: Dict[str, str] = {
    "breakfast": "6:15 AM (75 mins before meal)",
    "lunch": "10:30 AM (105 mins before meal)",
    "evening_snacks": "3:15 PM (90 mins before meal)",
    "dinner": "5:45 PM (105 mins before meal)",
}

SLOT_LABELS: Dict[str, str] = {
    "breakfast": "Breakfast",
    "lunch": "Lunch",
    "evening_snacks": "Evening Snacks",
    "dinner": "Dinner",
}


class SkipRiskPredictor:
    """Loads the evaluated scikit-learn pipeline and serves skip-risk predictions."""

    def __init__(self) -> None:
        self._bundle: Dict[str, Any] | None = None
        self._eval_report: Dict[str, Any] | None = None

    def ensure_loaded(self) -> None:
        if not MODEL_ARTIFACT_PATH.exists() or not EVAL_ARTIFACT_PATH.exists():
            train_and_evaluate(save_artifacts=True)
        if self._bundle is None:
            self._bundle = joblib.load(MODEL_ARTIFACT_PATH)
        if self._eval_report is None:
            self._eval_report = json.loads(EVAL_ARTIFACT_PATH.read_text(encoding="utf-8"))

    def get_evaluation_report(self) -> Dict[str, Any]:
        self.ensure_loaded()
        assert self._eval_report is not None
        return self._eval_report

    def retrain(self) -> Dict[str, Any]:
        report = train_and_evaluate(save_artifacts=True)
        self._bundle = joblib.load(MODEL_ARTIFACT_PATH)
        self._eval_report = report
        return report

    def predict(self, req: SkipRiskPredictRequest) -> Dict[str, Any]:
        self.ensure_loaded()
        assert self._bundle is not None

        pipeline = self._bundle["pipeline"]
        model_name = self._bundle["model_name"]
        version = self._bundle["version"]

        menu_text = ", ".join(item.strip() for item in req.menu_items if item.strip())
        hist_skip_rate = min(1.0, req.historical_skip_count / max(1, req.hostel_capacity))

        row = {
            "hostel_id": req.hostel_id,
            "hostel_capacity": req.hostel_capacity,
            "day_of_week": req.day_of_week,
            "meal_type": req.meal_type,
            "weather": req.weather or "clear",
            "previous_meal_rating": req.previous_meal_rating,
            "historical_skip_rate": round(hist_skip_rate, 4),
            "historical_skip_count": req.historical_skip_count,
            "student_preference_match": req.student_preference_match,
            "historical_backup_orders": req.historical_backup_orders,
            "menu_text": menu_text,
        }
        frame = pd.DataFrame([row])[ALL_FEATURE_COLUMNS]
        prob = float(pipeline.predict_proba(frame)[0, 1])
        prob_rounded = round(prob, 2)

        if prob_rounded >= 0.65:
            risk_level: RiskLevel = "High"
            recommendation = "Open backup meal batch"
        elif prob_rounded >= 0.35:
            risk_level = "Medium"
            recommendation = "Monitor demand and prepare standby pool"
        else:
            risk_level = "Low"
            recommendation = "No backup batch needed"

        # Expected pooled batch demand blends predicted skippers * capture rate with historical backup demand
        expected_skippers = req.hostel_capacity * prob
        capture_rate = 0.22 if risk_level == "High" else (0.15 if risk_level == "Medium" else 0.08)
        blended_demand = round(0.65 * (expected_skippers * capture_rate) + 0.35 * req.historical_backup_orders)
        predicted_demand = max(0, int(blended_demand))

        factors: List[str] = []
        if req.previous_meal_rating <= 2.8:
            factors.append(f"Low prior meal rating ({req.previous_meal_rating}/5)")
        if req.student_preference_match <= 0.55:
            factors.append(f"Weak preference alignment ({round(req.student_preference_match * 100)}%)")
        if hist_skip_rate >= 0.35:
            factors.append(f"Elevated lagged hostel skips ({req.historical_skip_count} students)")
        if req.weather in ("rainy", "hot"):
            factors.append(f"Weather factor ({req.weather}) lifts delivery demand")
        if not factors:
            factors.append(f"Menu appeal & historical {req.meal_type.replace('_', ' ')} trend")

        return {
            "meal": f"{req.day_of_week} {SLOT_LABELS[req.meal_type]}",
            "skip_probability": prob_rounded,
            "risk_level": risk_level,
            "predicted_demand": predicted_demand,
            "recommended_batch_opening_time": BATCH_OPENING_WINDOWS[req.meal_type],
            "recommendation": recommendation,
            "model_name": model_name,
            "model_version": version,
            "is_demo_baseline": True,
            "top_factors": factors,
            "input_features": row,
        }


_predictor = SkipRiskPredictor()


def get_skip_predictor() -> SkipRiskPredictor:
    return _predictor
