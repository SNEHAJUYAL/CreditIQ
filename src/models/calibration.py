"""
CreditIQ — Temporal Probability Calibration
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression

from src.models.metrics import evaluate_probabilities


ROOT = Path(__file__).resolve().parents[2]

OUTPUT = ROOT / "outputs" / "models"
MODELS = ROOT / "models"


def logit_transform(probabilities):

    probabilities = np.clip(
        np.asarray(probabilities),
        1e-6,
        1 - 1e-6
    )

    return np.log(
        probabilities / (1 - probabilities)
    ).reshape(-1, 1)


def main():

    df = pd.read_parquet(
        OUTPUT / "all_validation_predictions.parquet"
    )

    df["issue_d"] = pd.to_datetime(df["issue_d"])

    cutoff = pd.Timestamp("2013-07-01")

    calibration = df.loc[
        df["issue_d"] < cutoff
    ].copy()

    evaluation = df.loc[
        df["issue_d"] >= cutoff
    ].copy()

    for frame in [calibration, evaluation]:

        if frame["default_flag"].nunique() != 2:
            raise ValueError("Insufficient calibration classes")

    print("\nCALIBRATION DATASET")
    print("Calibration rows:", len(calibration))
    print("Evaluation rows:", len(evaluation))

    results = []

    for model in [
        "logistic_regression",
        "random_forest",
        "gradient_boosting"
    ]:

        p_cal = calibration[model].to_numpy()
        p_eval = evaluation[model].to_numpy()

        y_cal = calibration["default_flag"].astype(int)
        y_eval = evaluation["default_flag"].astype(int)

        sigmoid = LogisticRegression(
            max_iter=1000
        )

        sigmoid.fit(
            logit_transform(p_cal),
            y_cal
        )

        isotonic = IsotonicRegression(
            out_of_bounds="clip"
        )

        isotonic.fit(p_cal, y_cal)

        probabilities = {

            "uncalibrated": p_eval,

            "sigmoid": sigmoid.predict_proba(
                logit_transform(p_eval)
            )[:, 1],

            "isotonic": isotonic.predict(p_eval)

        }

        for method, probs in probabilities.items():

            metrics = evaluate_probabilities(
                y_eval, probs
            )

            results.append({
                "model": model,
                "calibration": method,
                **metrics
            })

        joblib.dump(
            sigmoid,
            MODELS / f"{model}_sigmoid.joblib"
        )

        joblib.dump(
            isotonic,
            MODELS / f"{model}_isotonic.joblib"
        )

    comparison = pd.DataFrame(results)

    comparison["calibration_bias_pp"] = (
        comparison["mean_predicted_probability"]
        - comparison["actual_charge_off_rate"]
    ) * 100

    comparison = comparison.sort_values(
        ["log_loss", "brier_score"]
    )

    comparison.to_csv(
        OUTPUT / "calibration_comparison.csv",
        index=False
    )

    print("\nCALIBRATION COMPARISON")

    print(
        comparison[
            [
                "model",
                "calibration",
                "roc_auc",
                "brier_score",
                "log_loss",
                "calibration_bias_pp"
            ]
        ].round(6).to_string(index=False)
    )

    print("\nCalibration analysis completed.")
    print("2014 test dataset remains reserved.")


if __name__ == "__main__":
    main()
