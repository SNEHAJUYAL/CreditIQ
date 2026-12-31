"""
CreditIQ — Baseline Credit Risk Models
"""

import json
import time

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline

from src.models.preprocessing import build_preprocessor
from src.models.metrics import evaluate_probabilities
from src.models.build_dataset import load_config

from src.preprocessing.leakage import (
    load_policy,
    get_features
)


ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data" / "modeling"
MODELS = ROOT / "models"
OUTPUT = ROOT / "outputs" / "models"


def prepare_features(df, features, categorical):

    result = df[features].copy()

    for column in result.columns:

        if column in categorical:

            result[column] = (
                result[column]
                .astype(object)
                .where(result[column].notna(), np.nan)
            )

        else:

            result[column] = (
                pd.to_numeric(
                    result[column],
                    errors="raise"
                )
                .astype(float)
                .replace([np.inf, -np.inf], np.nan)
            )

    return result


def main():

    config = load_config()
    policy = load_policy()

    MODELS.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)

    train = pd.read_parquet(
        DATA / "train.parquet"
    )

    validation = pd.read_parquet(
        DATA / "validation.parquet"
    )

    if train["issue_d"].max() >= validation["issue_d"].min():
        raise ValueError("Temporal overlap detected")

    if set(train["id"]) & set(validation["id"]):
        raise ValueError("Loan ID overlap detected")

    features = [
        col for col in get_features(
            policy,
            config["dataset"]["model_type"]
        )
        if col != "term_months"
    ]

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

    print("\nCREDITIQ MODEL TRAINING")
    print("=" * 65)

    print("Training rows:", f"{len(train):,}")
    print("Validation rows:", f"{len(validation):,}")
    print("Numerical features:", len(numeric))
    print("Categorical features:", len(categorical))

    print(
        "Training charge-off rate:",
        round(y_train.mean() * 100, 4)
    )

    print(
        "Validation charge-off rate:",
        round(y_val.mean() * 100, 4)
    )

    models = {

        "logistic_regression": Pipeline([

            (
                "preprocessing",
                build_preprocessor(
                    numeric,
                    categorical,
                    scale=True
                )
            ),

            (
                "model",
                LogisticRegression(
                    **config["logistic_regression"],
                    random_state=config["random_state"]
                )
            )

        ]),

        "random_forest": Pipeline([

            (
                "preprocessing",
                build_preprocessor(
                    numeric,
                    categorical,
                    scale=False
                )
            ),

            (
                "model",
                RandomForestClassifier(
                    **config["random_forest"],
                    random_state=config["random_state"]
                )
            )

        ])

    }

    results = []

    predictions = validation[
        ["id", "issue_d", "default_flag"]
    ].copy()

    baseline_probs = np.full(
        len(y_val),
        y_train.mean()
    )

    baseline_metrics = evaluate_probabilities(
        y_val, baseline_probs
    )

    results.append({
        "model": "constant_baseline",
        "training_seconds": 0,
        **baseline_metrics
    })

    for name, model in models.items():

        print(f"\nTraining {name}...")

        start = time.perf_counter()

        model.fit(X_train, y_train)

        duration = time.perf_counter() - start

        probabilities = model.predict_proba(
            X_val
        )[:, 1]

        metrics = evaluate_probabilities(
            y_val,
            probabilities
        )

        train_probabilities = model.predict_proba(
            X_train
        )[:, 1]

        train_metrics = evaluate_probabilities(
            y_train,
            train_probabilities
        )

        metrics["train_roc_auc"] = (
            train_metrics["roc_auc"]
        )

        metrics["auc_gap"] = round(
            train_metrics["roc_auc"]
            - metrics["roc_auc"], 6
        )

        results.append({
            "model": name,
            "training_seconds": round(duration, 3),
            **metrics
        })

        predictions[name] = probabilities

        joblib.dump(
            model,
            MODELS / f"{name}.joblib",
            compress=3
        )

        print(json.dumps(metrics, indent=4))

    comparison = pd.DataFrame(results)

    comparison.to_csv(
        OUTPUT / "baseline_model_comparison.csv",
        index=False
    )

    predictions.to_parquet(
        OUTPUT / "validation_predictions.parquet",
        index=False,
        compression="zstd"
    )

    print("\nMODEL COMPARISON")
    print("=" * 80)

    print(
        comparison[
            [
                "model",
                "roc_auc",
                "gini",
                "ks_statistic",
                "average_precision",
                "brier_score",
                "log_loss"
            ]
        ].to_string(index=False)
    )

    print("\nModel training completed.")
    print("Test dataset remains untouched.")


if __name__ == "__main__":
    main()
