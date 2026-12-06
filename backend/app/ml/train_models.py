import json
from pathlib import Path
from typing import Any, Dict, List
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from app.ml.dataset_builder import generate_simulated_meal_history
from app.ml.transforms import sparse_to_dense

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
MODEL_ARTIFACT_PATH = ARTIFACTS_DIR / "skip_risk_model.joblib"
EVAL_ARTIFACT_PATH = ARTIFACTS_DIR / "model_comparison.json"

CATEGORICAL_FEATURES = ["hostel_id", "day_of_week", "meal_type", "weather"]
NUMERIC_FEATURES = [
    "hostel_capacity",
    "previous_meal_rating",
    "historical_skip_rate",
    "historical_skip_count",
    "student_preference_match",
    "historical_backup_orders",
]
TEXT_FEATURE = "menu_text"
ALL_FEATURE_COLUMNS = CATEGORICAL_FEATURES + NUMERIC_FEATURES + [TEXT_FEATURE]


def build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
            ("num", StandardScaler(), NUMERIC_FEATURES),
            ("menu_tfidf", TfidfVectorizer(max_features=80, ngram_range=(1, 2)), TEXT_FEATURE),
        ],
        remainder="drop",
    )


def chronological_split(df: pd.DataFrame, train_fraction: float = 0.75):
    """Split strictly by date so training never leaks future meals into earlier periods."""
    unique_dates = sorted(df["meal_date"].unique())
    split_idx = max(1, int(len(unique_dates) * train_fraction))
    cutoff_date = unique_dates[split_idx - 1]
    train_df = df[df["meal_date"] <= cutoff_date].copy()
    test_df = df[df["meal_date"] > cutoff_date].copy()
    return train_df, test_df, str(cutoff_date)


def train_and_evaluate(
    weeks: int = 16,
    save_artifacts: bool = True,
) -> Dict[str, Any]:
    df = generate_simulated_meal_history(weeks=weeks)
    train_df, test_df, cutoff_date = chronological_split(df)

    X_train = train_df[ALL_FEATURE_COLUMNS]
    y_train = train_df["high_skip_target"].values
    X_test = test_df[ALL_FEATURE_COLUMNS]
    y_test = test_df["high_skip_target"].values

    candidates = {
        "Logistic Regression": Pipeline(
            [
                ("prep", build_preprocessor()),
                ("clf", LogisticRegression(max_iter=1000, random_state=42)),
            ]
        ),
        "Random Forest": Pipeline(
            [
                ("prep", build_preprocessor()),
                ("dense", FunctionTransformer(sparse_to_dense, accept_sparse=True)),
                (
                    "clf",
                    RandomForestClassifier(
                        n_estimators=180,
                        max_depth=10,
                        min_samples_leaf=3,
                        random_state=42,
                    ),
                ),
            ]
        ),
        "Gradient Boosting": Pipeline(
            [
                ("prep", build_preprocessor()),
                ("dense", FunctionTransformer(sparse_to_dense, accept_sparse=True)),
                (
                    "clf",
                    GradientBoostingClassifier(
                        n_estimators=140,
                        learning_rate=0.08,
                        max_depth=3,
                        random_state=42,
                    ),
                ),
            ]
        ),
    }

    comparisons: List[Dict[str, Any]] = []
    best_name = ""
    best_auc = -1.0
    best_pipeline = None

    for name, pipeline in candidates.items():
        pipeline.fit(X_train, y_train)
        y_prob = pipeline.predict_proba(X_test)[:, 1]
        y_pred = (y_prob >= 0.5).astype(int)

        precision = float(precision_score(y_test, y_pred, zero_division=0))
        recall = float(recall_score(y_test, y_pred, zero_division=0))
        f1 = float(f1_score(y_test, y_pred, zero_division=0))
        roc_auc = float(roc_auc_score(y_test, y_prob))
        cm = confusion_matrix(y_test, y_pred, labels=[0, 1]).tolist()

        metrics_row = {
            "model_name": name,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1_score": round(f1, 4),
            "roc_auc": round(roc_auc, 4),
            "confusion_matrix": cm,  # [[TN, FP], [FN, TP]]
        }
        comparisons.append(metrics_row)

        if roc_auc > best_auc:
            best_auc = roc_auc
            best_name = name
            best_pipeline = pipeline

    report = {
        "selected_model": best_name,
        "dataset_source": "simulated_campus_baseline",
        "is_demo_baseline": True,
        "leakage_guard": "chronological_split_and_shifted_lag_features",
        "train_cutoff_date": cutoff_date,
        "train_samples": int(len(train_df)),
        "test_samples": int(len(test_df)),
        "positive_rate_test": round(float(np.mean(y_test)), 4),
        "models": comparisons,
    }

    if save_artifacts and best_pipeline is not None:
        ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "pipeline": best_pipeline,
                "model_name": best_name,
                "feature_columns": ALL_FEATURE_COLUMNS,
                "version": "v1.0-baseline",
            },
            MODEL_ARTIFACT_PATH,
        )
        EVAL_ARTIFACT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report


if __name__ == "__main__":
    summary = train_and_evaluate()
    print(json.dumps(summary, indent=2))
