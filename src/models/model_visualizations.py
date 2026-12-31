"""
CreditIQ — Model Performance Visualizations
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from sklearn.metrics import (
    roc_curve,
    roc_auc_score,
    precision_recall_curve,
    average_precision_score,
    confusion_matrix
)

from sklearn.calibration import calibration_curve


ROOT = Path(__file__).resolve().parents[2]

OUTPUT = ROOT / "outputs" / "models"
FIGURES = ROOT / "outputs" / "figures"

FIGURES.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid")

COLORS = {
    "logistic_regression": "#154C79",
    "random_forest": "#00897B",
    "gradient_boosting": "#C47A15"
}

LABELS = {
    "logistic_regression": "Logistic Regression",
    "random_forest": "Random Forest",
    "gradient_boosting": "Gradient Boosting"
}


def save_plot(filename):

    plt.tight_layout()

    plt.savefig(
        FIGURES / filename,
        dpi=300,
        bbox_inches="tight",
        facecolor="white"
    )

    plt.close()


def main():

    df = pd.read_parquet(
        OUTPUT / "all_validation_predictions.parquet"
    )

    y = df["default_flag"].astype(int)

    # 1. ROC curves

    plt.figure(figsize=(10, 7))

    for model, color in COLORS.items():

        fpr, tpr, _ = roc_curve(y, df[model])

        auc = roc_auc_score(y, df[model])

        plt.plot(
            fpr,
            tpr,
            color=color,
            linewidth=2.5,
            label=f"{LABELS[model]} (AUC {auc:.4f})"
        )

    plt.plot(
        [0, 1], [0, 1],
        "--",
        color="gray",
        label="Random classifier"
    )

    plt.title(
        "CreditIQ | ROC Curve Comparison",
        fontsize=16,
        fontweight="bold"
    )

    plt.xlabel("False positive rate")
    plt.ylabel("True positive rate")
    plt.legend()

    save_plot("01_roc_curves.png")

    # 2. Precision-recall curves

    plt.figure(figsize=(10, 7))

    for model, color in COLORS.items():

        precision, recall, _ = (
            precision_recall_curve(y, df[model])
        )

        ap = average_precision_score(
            y, df[model]
        )

        plt.plot(
            recall,
            precision,
            color=color,
            linewidth=2,
            label=f"{LABELS[model]} (AP {ap:.4f})"
        )

    plt.axhline(
        y.mean(),
        linestyle="--",
        color="gray",
        label="Observed event rate"
    )

    plt.title(
        "CreditIQ | Precision–Recall Comparison",
        fontsize=16,
        fontweight="bold"
    )

    plt.xlabel("Recall")
    plt.ylabel("Precision")
    plt.legend()

    save_plot("02_precision_recall.png")

    # 3. Calibration curves

    plt.figure(figsize=(10, 7))

    for model, color in COLORS.items():

        actual, predicted = calibration_curve(
            y,
            df[model],
            n_bins=10,
            strategy="quantile"
        )

        plt.plot(
            predicted,
            actual,
            marker="o",
            linewidth=2,
            color=color,
            label=LABELS[model]
        )

    limit = max(
        max(line.get_xdata().max(),
            line.get_ydata().max())
        for line in plt.gca().lines
    ) * 1.1

    plt.plot(
        [0, limit],
        [0, limit],
        "--",
        color="gray",
        label="Perfect calibration"
    )

    plt.title(
        "CreditIQ | Probability Calibration",
        fontsize=16,
        fontweight="bold"
    )

    plt.xlabel("Mean predicted probability")
    plt.ylabel("Observed charge-off rate")
    plt.legend()

    save_plot("03_calibration_curves.png")

    # 4. KS curves

    plt.figure(figsize=(10, 7))

    for model, color in COLORS.items():

        fpr, tpr, thresholds = roc_curve(
            y, df[model]
        )

        difference = tpr - fpr

        finite = np.isfinite(thresholds)

        plt.plot(
            thresholds[finite],
            difference[finite],
            color=color,
            linewidth=2,
            label=(
                f"{LABELS[model]} "
                f"(KS {np.max(abs(difference)):.4f})"
            )
        )

    plt.title(
        "CreditIQ | KS Separation",
        fontsize=16,
        fontweight="bold"
    )

    plt.xlabel("Probability threshold")
    plt.ylabel("True positive rate − false positive rate")
    plt.legend()

    save_plot("04_ks_curves.png")

    # 5. Confusion matrices
    # Illustrative threshold, not a lending policy.

    threshold = 0.20

    fig, axes = plt.subplots(
        1, 3,
        figsize=(17, 5)
    )

    for ax, model in zip(axes, COLORS):

        predicted = (
            df[model] >= threshold
        ).astype(int)

        matrix = confusion_matrix(
            y, predicted, labels=[0, 1]
        )

        sns.heatmap(
            matrix,
            annot=True,
            fmt=",d",
            cmap="Blues",
            cbar=False,
            ax=ax,
            xticklabels=["Low", "High"],
            yticklabels=["Paid", "Charged off"]
        )

        ax.set_title(LABELS[model])
        ax.set_xlabel("Predicted risk")
        ax.set_ylabel("Observed outcome")

    fig.suptitle(
        "CreditIQ | Confusion Matrices at 20% Threshold",
        fontsize=16,
        fontweight="bold"
    )

    save_plot("05_confusion_matrices.png")

    # 6. Probability distributions

    fig, axes = plt.subplots(
        1, 3,
        figsize=(17, 5)
    )

    for ax, model in zip(axes, COLORS):

        for target, label, color in [
            (0, "Fully paid", "#154C79"),
            (1, "Charged off", "#C47A15")
        ]:

            ax.hist(
                df.loc[y == target, model],
                bins=np.linspace(0, 1, 61),
                density=True,
                alpha=0.55,
                color=color,
                label=label
            )

        ax.set_title(LABELS[model])
        ax.set_xlabel("Predicted probability")
        ax.set_ylabel("Density")
        ax.legend()

    fig.suptitle(
        "CreditIQ | Risk Score Distributions",
        fontsize=16,
        fontweight="bold"
    )

    save_plot("06_probability_distributions.png")

    print("\nSix evaluation charts generated.")

    for file in sorted(FIGURES.glob("*.png")):
        print(file.name)


if __name__ == "__main__":
    main()
