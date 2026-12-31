"""
CreditIQ — Population Stability Monitoring
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.models.champion import CreditIQModel


ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data" / "modeling"
OUTPUT = ROOT / "outputs" / "models"


def calculate_psi(reference, current, bins=10):

    reference = pd.to_numeric(
        pd.Series(reference),
        errors="coerce"
    ).astype(float).replace(
        [np.inf, -np.inf], np.nan
    )

    current = pd.to_numeric(
        pd.Series(current),
        errors="coerce"
    ).astype(float).replace(
        [np.inf, -np.inf], np.nan
    )

    if reference.empty or current.empty:
        raise ValueError("Empty PSI population")

    valid_reference = reference.dropna()

    if valid_reference.empty:
        raise ValueError("Reference feature entirely missing")

    if valid_reference.nunique() == 1:

        value = valid_reference.iloc[0]

        edges = np.array([
            -np.inf,
            value,
            np.nextafter(value, np.inf),
            np.inf
        ])

    else:

        quantiles = np.linspace(0, 1, bins + 1)

        edges = np.unique(
            np.quantile(valid_reference, quantiles)
        )

        edges[0] = -np.inf
        edges[-1] = np.inf

    ref_counts = np.histogram(
        reference.dropna(), bins=edges
    )[0]

    cur_counts = np.histogram(
        current.dropna(), bins=edges
    )[0]

    ref_counts = np.append(
        ref_counts, reference.isna().sum()
    )

    cur_counts = np.append(
        cur_counts, current.isna().sum()
    )

    epsilon = 1e-6

    expected = ref_counts / len(reference)
    actual = cur_counts / len(current)

    expected = np.maximum(expected, epsilon)
    actual = np.maximum(actual, epsilon)

    expected = expected / expected.sum()
    actual = actual / actual.sum()

    contributions = (
        (actual - expected)
        * np.log(actual / expected)
    )

    return float(contributions.sum())


def classify_psi(value):

    if value < 0.10:
        return "Low shift"

    if value <= 0.25:
        return "Moderate shift"

    return "Substantial shift"


def main():

    OUTPUT.mkdir(parents=True, exist_ok=True)

    validation = pd.read_parquet(
        DATA / "validation.parquet"
    )

    test = pd.read_parquet(
        DATA / "test.parquet"
    )

    model = CreditIQModel()

    _, validation_scores = model.predict(validation)

    _, test_scores = model.predict(test)

    score_psi = calculate_psi(
        validation_scores,
        test_scores
    )

    monitored_features = [
        "fico_midpoint",
        "annual_inc",
        "loan_amnt",
        "loan_to_income",
        "dti",
        "revolving_utilization",
        "revol_bal",
        "open_acc",
        "inq_last_6mths",
        "credit_history_years"
    ]

    results = []

    for feature in monitored_features:

        psi = calculate_psi(
            validation[feature],
            test[feature]
        )

        results.append({

            "feature": feature,
            "psi": round(psi, 6),
            "status": classify_psi(psi),

            "reference_missing_pct": round(
                validation[feature].isna().mean() * 100,
                4
            ),

            "current_missing_pct": round(
                test[feature].isna().mean() * 100,
                4
            )
        })

    report = pd.DataFrame(results)

    report = report.sort_values(
        "psi", ascending=False
    )

    report.to_csv(
        OUTPUT / "feature_stability.csv",
        index=False
    )

    summary = {

        "reference_year": 2013,

        "evaluation_year": 2014,

        "reference_records": len(validation),

        "evaluation_records": len(test),

        "score_psi": round(score_psi, 6),

        "score_status": classify_psi(score_psi),

        "features_monitored": len(report),

        "substantial_shift_features": int(
            report["status"]
            .eq("Substantial shift")
            .sum()
        ),

        "moderate_shift_features": int(
            report["status"]
            .eq("Moderate shift")
            .sum()
        )
    }

    with (
        OUTPUT / "model_stability.json"
    ).open("w", encoding="utf-8") as file:

        json.dump(summary, file, indent=4)

    print("\nCREDITIQ MODEL STABILITY REPORT")
    print("=" * 70)

    print(json.dumps(summary, indent=4))

    print("\nFEATURE STABILITY")

    print(report.to_string(index=False))

    print("\nSTABILITY MONITORING COMPLETED")


if __name__ == "__main__":
    main()
