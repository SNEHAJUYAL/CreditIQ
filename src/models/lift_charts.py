"""
CreditIQ — Risk Decile and Lift Analysis
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


ROOT = Path(__file__).resolve().parents[2]

OUTPUT = ROOT / "outputs" / "models"
FIGURES = ROOT / "outputs" / "figures"

sns.set_theme(style="whitegrid")


def save(name):

    plt.tight_layout()

    plt.savefig(
        FIGURES / name,
        dpi=300,
        bbox_inches="tight",
        facecolor="white"
    )

    plt.close()


def main():

    df = pd.read_csv(
        OUTPUT / "risk_decile_analysis.csv"
    )

    FIGURES.mkdir(parents=True, exist_ok=True)

    # Cumulative gains

    plt.figure(figsize=(10, 7))

    plt.plot(
        [0] + df["cumulative_population_pct"].tolist(),
        [0] + df["cumulative_capture_pct"].tolist(),
        color="#154C79",
        linewidth=3,
        marker="o",
        label="Calibrated Gradient Boosting"
    )

    plt.plot(
        [0, 100],
        [0, 100],
        "--",
        color="gray",
        label="Random selection"
    )

    plt.title(
        "CreditIQ | Cumulative Charge-Off Capture",
        fontsize=16,
        fontweight="bold"
    )

    plt.xlabel("Highest-risk loans selected (%)")
    plt.ylabel("Total charge-offs captured (%)")

    plt.legend()

    save("07_cumulative_gains.png")

    # Decile lift

    plt.figure(figsize=(10, 7))

    bars = plt.bar(
        df["risk_decile"],
        df["lift"],
        color="#154C79"
    )

    plt.axhline(
        1,
        color="#C47A15",
        linestyle="--",
        label="Portfolio average"
    )

    plt.bar_label(
        bars,
        fmt="%.2fx",
        padding=4
    )

    plt.xticks(range(1, 11))

    plt.title(
        "CreditIQ | Risk Decile Lift",
        fontsize=16,
        fontweight="bold"
    )

    plt.xlabel("Risk decile (1 = highest risk)")
    plt.ylabel("Lift relative to portfolio average")

    plt.legend()

    save("08_decile_lift.png")

    # Calibration by risk decile

    plt.figure(figsize=(10, 7))

    plt.plot(
        df["risk_decile"],
        df["average_probability"] * 100,
        marker="o",
        linewidth=2.5,
        color="#154C79",
        label="Predicted"
    )

    plt.plot(
        df["risk_decile"],
        df["actual_charge_off_rate"] * 100,
        marker="o",
        linewidth=2.5,
        color="#00897B",
        label="Observed"
    )

    plt.xticks(range(1, 11))

    plt.title(
        "CreditIQ | Predicted vs Observed Charge-Off Rate",
        fontsize=15,
        fontweight="bold"
    )

    plt.xlabel("Risk decile (1 = highest risk)")
    plt.ylabel("Charge-off rate (%)")

    plt.legend()

    save("09_decile_calibration.png")

    print("Three final evaluation charts generated.")


if __name__ == "__main__":
    main()
