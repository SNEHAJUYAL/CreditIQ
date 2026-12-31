"""
CreditIQ — Histogram Gradient Boosting
"""

import json
import time
from pathlib import Path

import joblib
import pandas as pd

from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.pipeline import Pipeline

from src.models.preprocessing import build_preprocessor
from src.models.train_baselines import prepare_features
from src.models.metrics import evaluate_probabilities
from src.preprocessing.leakage import load_policy


ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data" / "modeling"
MODELS = ROOT / "models"
OUTPUT = ROOT / "outputs" / "models"


def main():

    train = pd.read_parquet(
        DATA / "train.parquet"
    )

    validation = pd.read_parquet(
        DATA / "validation.parquet"
    )

    with (
        OUTPUT / "model_features.json"
    ).open(encoding="utf-8") as file:

        features = json.load(file)

    policy = load_policy()

    categorical = [
        col for col in
        policy["application_model"]["categorical"]
        if col in features
    ]

    numeric = [
        col for col in features
        if col not in categorical
    ]

    X_train = prepare_features(
        train, features, categorical
    )

    X_val = prepare_features(
        validation, features, categorical
    )

    y_train = train["default_flag"].astype(int)
    y_val = validation["default_flag"].astype(int)

    preprocessing = build_preprocessor(
        numeric,
        categorical,
        scale=False
    )

    preprocessing.set_params(
        sparse_threshold=0.0
    )

    classifier = HistGradientBoostingClassifier(
        learning_rate=0.05,
        max_iter=200,
        max_leaf_nodes=15,
        max_depth=5,
        min_samples_leaf=100,
        l2_regularization=5.0,
        early_stopping=False,
        random_state=42
    )

    model = Pipeline([
        ("preprocessing", preprocessing),
        ("model", classifier)
    ])

    print("\nTRAINING HISTOGRAM GRADIENT BOOSTING")

    start = time.perf_counter()

    model.fit(X_train, y_train)

    duration = time.perf_counter() - start

    train_probs = model.predict_proba(
        X_train
    )[:, 1]

    val_probs = model.predict_proba(
        X_val
    )[:, 1]

    metrics = evaluate_probabilities(
        y_val, val_probs
    )

    train_metrics = evaluate_probabilities(
        y_train, train_probs
    )

    metrics["model"] = "gradient_boosting"

    metrics["training_seconds"] = round(
        duration, 3
    )

    metrics["train_roc_auc"] = (
        train_metrics["roc_auc"]
    )

    metrics["auc_gap"] = round(
        train_metrics["roc_auc"]
        - metrics["roc_auc"], 6
    )

    joblib.dump(
        model,
        MODELS / "gradient_boosting.joblib",
        compress=3
    )

    comparison = pd.read_csv(
        OUTPUT / "baseline_model_comparison.csv"
    )

    comparison = pd.concat(
        [comparison, pd.DataFrame([metrics])],
        ignore_index=True
    )

    comparison.to_csv(
        OUTPUT / "all_model_comparison.csv",
        index=False
    )

    predictions = pd.read_parquet(
        OUTPUT / "validation_predictions.parquet"
    )

    if not predictions["id"].reset_index(
        drop=True
    ).equals(
        validation["id"].reset_index(drop=True)
    ):
        raise ValueError("Prediction ID mismatch")

    predictions["gradient_boosting"] = val_probs

    predictions.to_parquet(
        OUTPUT / "all_validation_predictions.parquet",
        index=False,
        compression="zstd"
    )

    print("\nGRADIENT BOOSTING RESULTS")
    print(json.dumps(metrics, indent=4))

    print("\nALL MODEL COMPARISON")

    print(
        comparison[
            [
                "model",
                "roc_auc",
                "gini",
                "ks_statistic",
                "average_precision",
                "brier_score",
                "log_loss",
                "auc_gap"
            ]
        ].round(6).to_string(index=False)
    )

    print("\nGradient boosting completed.")


if __name__ == "__main__":
    main()
