"""
CreditIQ — Final Retrospective Out-of-Time Evaluation
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.models.champion import CreditIQModel
from src.models.metrics import evaluate_probabilities


ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data" / "modeling"
OUTPUT = ROOT / "outputs" / "models"


def create_deciles(df):

    result = df.sort_values(
        ["charge_off_probability", "id"],
        ascending=[False, True]
    ).reset_index(drop=True)

    result["risk_decile"] = (
        np.arange(len(result)) * 10 // len(result)
    ) + 1

    deciles = result.groupby(
        "risk_decile"
    ).agg(

        loans=("id", "count"),

        charged_off=("default_flag", "sum"),

        average_probability=(
            "charge_off_probability", "mean"
        ),

        actual_charge_off_rate=(
            "default_flag", "mean"
        ),

        minimum_probability=(
            "charge_off_probability", "min"
        ),

        maximum_probability=(
            "charge_off_probability", "max"
        )

    ).reset_index()

    overall = result["default_flag"].mean()

    deciles["lift"] = (
        deciles["actual_charge_off_rate"] / overall
    )

    deciles["cumulative_loans"] = (
        deciles["loans"].cumsum()
    )

    deciles["cumulative_charge_offs"] = (
        deciles["charged_off"].cumsum()
    )

    deciles["cumulative_capture_pct"] = (
        deciles["cumulative_charge_offs"]
        / deciles["charged_off"].sum() * 100
    )

    deciles["cumulative_population_pct"] = (
        deciles["cumulative_loans"]
        / deciles["loans"].sum() * 100
    )

    return result, deciles


def main():

    OUTPUT.mkdir(parents=True, exist_ok=True)

    test = pd.read_parquet(
        DATA / "test.parquet"
    )

    train_ids = pd.read_parquet(
        DATA / "train.parquet",
        columns=["id"]
    )

    val_ids = pd.read_parquet(
        DATA / "validation.parquet",
        columns=["id"]
    )

    if len(test) != 162570:
        raise ValueError("Unexpected test population")

    if test["id"].duplicated().any():
        raise ValueError("Duplicate test IDs")

    if not test["issue_d"].dt.year.eq(2014).all():
        raise ValueError("Incorrect test dates")

    if set(test["id"]) & set(train_ids["id"]):
        raise ValueError("Training overlap")

    if set(test["id"]) & set(val_ids["id"]):
        raise ValueError("Validation overlap")

    model = CreditIQModel()

    raw, calibrated = model.predict(test)

    y = test["default_flag"].astype(int)

    raw_metrics = evaluate_probabilities(y, raw)

    final_metrics = evaluate_probabilities(
        y, calibrated
    )

    final_metrics["calibration_bias_pp"] = round(
        float((calibrated.mean() - y.mean()) * 100),
        6
    )

    # Baseline uses the historical training prevalence.

    train_target = pd.read_parquet(
        DATA / "train.parquet",
        columns=["default_flag"]
    )

    baseline = np.full(
        len(test),
        train_target["default_flag"].mean()
    )

    baseline_metrics = evaluate_probabilities(
        y, baseline
    )

    scored = test[
        ["id", "issue_d", "default_flag", "loan_amnt"]
    ].copy()

    scored["raw_probability"] = raw

    scored["charge_off_probability"] = calibrated

    scored["model_version"] = "1.0.0"

    scored, deciles = create_deciles(scored)

    scored.to_parquet(
        OUTPUT / "final_test_predictions.parquet",
        index=False,
        compression="zstd"
    )

    deciles.to_csv(
        OUTPUT / "risk_decile_analysis.csv",
        index=False
    )

    report = {

        "model": "Gradient Boosting",

        "calibration": "Sigmoid",

        "evaluation": "2014 retrospective test",

        "loan_term_months": 36,

        "test_records": len(test),

        "actual_charge_offs": int(y.sum()),

        "expected_charge_off_count": round(
            float(calibrated.sum()), 2
        ),

        "constant_baseline": baseline_metrics,

        "raw_model": raw_metrics,

        "calibrated_model": final_metrics,

        "top_decile_lift": round(
            float(deciles.iloc[0]["lift"]), 4
        ),

        "top_10pct_capture_pct": round(
            float(
                deciles.iloc[0]["cumulative_capture_pct"]
            ), 4
        ),

        "top_20pct_capture_pct": round(
            float(
                deciles.iloc[1]["cumulative_capture_pct"]
            ), 4
        )
    }

    with (
        OUTPUT / "final_test_metrics.json"
    ).open("w", encoding="utf-8") as file:

        json.dump(report, file, indent=4)

    print("\n" + "=" * 75)
    print("CREDITIQ FINAL MODEL EVALUATION")
    print("=" * 75)

    print(json.dumps(report, indent=4))

    print("\nRISK DECILE ANALYSIS")

    print(deciles.round(5).to_string(index=False))

    print("\nFINAL EVALUATION COMPLETED")


if __name__ == "__main__":
    main()
