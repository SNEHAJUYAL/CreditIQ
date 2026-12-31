"""
CreditIQ — Financial Analytics Visualizations
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


ROOT = Path(__file__).resolve().parents[2]

FINANCE = ROOT / "outputs" / "finance"
MODELS = ROOT / "outputs" / "models"
FIGURES = ROOT / "outputs" / "figures"

FIGURES.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid")

NAVY = "#154C79"
TEAL = "#00897B"
GOLD = "#C47A15"
RED = "#B43D4D"


def save(filename):

    plt.tight_layout()

    plt.savefig(
        FIGURES / filename,
        dpi=300,
        bbox_inches="tight",
        facecolor="white"
    )

    plt.close()


def main():

    scenarios = pd.read_csv(
        FINANCE / "profitability_scenarios.csv"
    )

    grade = pd.read_csv(
        FINANCE / "expected_loss_by_grade.csv"
    ).sort_values("grade")

    decile = pd.read_csv(
        FINANCE / "expected_loss_by_risk_decile.csv"
    ).sort_values("risk_decile")

    profit_grade = pd.read_csv(
        FINANCE / "profitability_baseline_by_grade.csv"
    ).sort_values("grade")

    stability = pd.read_csv(
        MODELS / "feature_stability.csv"
    ).sort_values("psi")

    # 1. Financial scenarios

    plt.figure(figsize=(10, 6))

    values = scenarios[
        "realized_loss_adjusted_contribution"
    ] / 1e6

    bars = plt.bar(
        scenarios["scenario"].str.title(),
        values,
        color=[TEAL, NAVY, GOLD]
    )

    plt.bar_label(
        bars, fmt="%.2f", padding=4
    )

    plt.axhline(0, color="black", linewidth=0.8)

    plt.title(
        "CreditIQ | Financial Scenario Comparison",
        fontsize=15,
        fontweight="bold"
    )

    plt.ylabel("Retrospective contribution ($ millions)")

    save("10_financial_scenarios.png")

    # 2. Expected and realized loss by grade

    x = np.arange(len(grade))

    plt.figure(figsize=(11, 6))

    plt.bar(
        x - 0.2,
        grade["expected_loss"] / 1e6,
        width=0.4,
        color=NAVY,
        label="Expected loss"
    )

    plt.bar(
        x + 0.2,
        grade["realized_loss_proxy"] / 1e6,
        width=0.4,
        color=GOLD,
        label="Realized loss proxy"
    )

    plt.xticks(x, grade["grade"])

    plt.title(
        "CreditIQ | Credit Loss by Grade",
        fontsize=15,
        fontweight="bold"
    )

    plt.xlabel("Credit grade")
    plt.ylabel("Loss ($ millions)")
    plt.legend()

    save("11_credit_loss_grade.png")

    # 3. Expected and realized loss by decile

    plt.figure(figsize=(11, 6))

    plt.plot(
        decile["risk_decile"],
        decile["expected_loss_rate_pct"],
        marker="o",
        linewidth=2.5,
        color=NAVY,
        label="Expected loss rate"
    )

    plt.plot(
        decile["risk_decile"],
        decile["realized_loss_rate_pct"],
        marker="o",
        linewidth=2.5,
        color=TEAL,
        label="Realized loss proxy rate"
    )

    plt.xticks(range(1, 11))

    plt.title(
        "CreditIQ | Loss Rate by Risk Decile",
        fontsize=15,
        fontweight="bold"
    )

    plt.xlabel("Risk decile (1 = highest risk)")
    plt.ylabel("Loss rate (%)")
    plt.legend()

    save("12_loss_rate_deciles.png")

    # 4. Return by credit grade

    plt.figure(figsize=(10, 6))

    colors = [
        TEAL if value >= 0 else RED
        for value in profit_grade["return_pct"]
    ]

    bars = plt.bar(
        profit_grade["grade"],
        profit_grade["return_pct"],
        color=colors
    )

    plt.bar_label(
        bars, fmt="%.2f%%", padding=4
    )

    plt.axhline(0, color="black", linewidth=1)

    plt.title(
        "CreditIQ | Baseline Contribution by Grade",
        fontsize=15,
        fontweight="bold"
    )

    plt.ylabel("Return on funded amount (%)")
    plt.xlabel("Credit grade")

    save("13_grade_profitability.png")

    # 5. Feature stability

    plt.figure(figsize=(11, 7))

    colors = [
        TEAL if value < 0.10
        else GOLD if value <= 0.25
        else RED
        for value in stability["psi"]
    ]

    plt.barh(
        stability["feature"],
        stability["psi"],
        color=colors
    )

    plt.axvline(
        0.10,
        linestyle="--",
        color=GOLD,
        label="Moderate shift threshold"
    )

    plt.axvline(
        0.25,
        linestyle="--",
        color=RED,
        label="Substantial shift threshold"
    )

    plt.title(
        "CreditIQ | Feature Stability Monitoring",
        fontsize=15,
        fontweight="bold"
    )

    plt.xlabel("Population Stability Index")
    plt.legend()

    save("14_feature_stability.png")

    print("\nFinancial visualizations completed.")

    print(
        "Total PNG charts:",
        len(list(FIGURES.glob("*.png")))
    )


if __name__ == "__main__":
    main()
