"""
CreditIQ — Credit Risk Evaluation Metrics
"""

import numpy as np

from sklearn.metrics import (
    roc_auc_score,
    average_precision_score,
    brier_score_loss,
    log_loss,
    roc_curve
)


def evaluate_probabilities(y_true, probabilities):

    probabilities = np.asarray(
        probabilities,
        dtype=float
    )

    if not np.isfinite(probabilities).all():
        raise ValueError("Non-finite probabilities")

    if (
        (probabilities < 0).any()
        or (probabilities > 1).any()
    ):
        raise ValueError("Probabilities outside [0, 1]")

    if len(np.unique(y_true)) != 2:
        raise ValueError("Both target classes required")

    auc = roc_auc_score(
        y_true,
        probabilities
    )

    fpr, tpr, _ = roc_curve(
        y_true,
        probabilities
    )

    ks = np.max(np.abs(tpr - fpr))

    return {

        "roc_auc": round(float(auc), 6),

        "gini": round(float(2 * auc - 1), 6),

        "ks_statistic": round(float(ks), 6),

        "average_precision": round(
            float(
                average_precision_score(
                    y_true,
                    probabilities
                )
            ), 6
        ),

        "brier_score": round(
            float(
                brier_score_loss(
                    y_true,
                    probabilities
                )
            ), 6
        ),

        "log_loss": round(
            float(
                log_loss(
                    y_true,
                    probabilities,
                    labels=[0, 1]
                )
            ), 6
        ),

        "actual_charge_off_rate": round(
            float(np.mean(y_true)), 6
        ),

        "mean_predicted_probability": round(
            float(np.mean(probabilities)), 6
        )

    }
