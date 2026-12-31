from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

OUT = Path("outputs/stress_testing")
FIG = OUT / "figures"

FIG.mkdir(parents=True, exist_ok=True)

forecast = pd.read_parquet(
    "outputs/forecasting/macroeconomic_forecast.parquet"
).sort_index()

assert len(forecast) == 12
assert forecast.index.is_unique
assert np.isfinite(forecast.to_numpy()).all()

# CreditIQ 2014 SQL portfolio results

LOANS = 162570
FUNDED = 2046040750.00
BASE_EL = 139441145.50
BASE_CONTRIBUTION = -44870408.20

# Illustrative sensitivity assumptions

UNEMPLOYMENT_SENSITIVITY = 0.10
INFLATION_SENSITIVITY = 0.03
RATE_PASS_THROUGH = 0.50
AVERAGE_BALANCE_RATIO = 0.55

scenarios = {
    "Optimistic": (-0.5, -0.5, -0.5),
    "Baseline": (0, 0, 0),
    "Adverse": (2, 1, 1),
    "Severe": (4, 2, 2),
}

results = []
monthly = []

print("=" * 75)
print("CREDITIQ | PORTFOLIO STRESS TESTING")
print("=" * 75)

for scenario, (u, inflation, rate) in scenarios.items():

    stressed = forecast.copy()

    stressed["unemployment_rate"] += u
    stressed["inflation_yoy"] += inflation
    stressed["federal_funds_rate"] += rate

    stressed["scenario"] = scenario

    monthly.append(stressed.reset_index())

    loss_multiplier = max(
        0,
        1
        + u * UNEMPLOYMENT_SENSITIVITY
        + inflation * INFLATION_SENSITIVITY
    )

    stressed_loss = min(
        BASE_EL * loss_multiplier,
        FUNDED
    )

    incremental_loss = stressed_loss - BASE_EL

    incremental_funding_cost = (
        FUNDED
        * AVERAGE_BALANCE_RATIO
        * RATE_PASS_THROUGH
        * rate / 100
    )

    contribution = (
        BASE_CONTRIBUTION
        - incremental_loss
        - incremental_funding_cost
    )

    results.append({
        "scenario": scenario,
        "loans": LOANS,
        "funded_amount": FUNDED,
        "avg_unemployment_pct":
            stressed["unemployment_rate"].mean(),
        "avg_inflation_pct":
            stressed["inflation_yoy"].mean(),
        "avg_federal_funds_pct":
            stressed["federal_funds_rate"].mean(),
        "loss_multiplier": loss_multiplier,
        "expected_loss": stressed_loss,
        "expected_loss_rate_pct":
            stressed_loss / FUNDED * 100,
        "incremental_loss": incremental_loss,
        "incremental_funding_cost":
            incremental_funding_cost,
        "contribution": contribution,
        "return_on_funded_pct":
            contribution / FUNDED * 100,
        "contribution_change":
            contribution - BASE_CONTRIBUTION,
    })

report = pd.DataFrame(results)
monthly = pd.concat(monthly, ignore_index=True)

assert len(report) == 4
assert len(monthly) == 48
assert report["expected_loss"].is_monotonic_increasing
assert report["contribution"].is_monotonic_decreasing
assert report["expected_loss"].between(0, FUNDED).all()

baseline = report.loc[
    report["scenario"] == "Baseline"
].iloc[0]

assert np.isclose(
    baseline["expected_loss"],
    BASE_EL,
    rtol=0,
    atol=0.01,
)

assert np.isclose(
    baseline["contribution"],
    BASE_CONTRIBUTION,
    rtol=0,
    atol=0.01,
)

report.to_csv(
    OUT / "portfolio_stress_results.csv",
    index=False,
)

report.to_parquet(
    OUT / "portfolio_stress_results.parquet",
    index=False,
)

monthly.to_csv(
    OUT / "monthly_macro_scenarios.csv",
    index=False,
)

assumptions = pd.DataFrame(
    scenarios.values(),
    index=scenarios.keys(),
    columns=[
        "unemployment_shock_pp",
        "inflation_shock_pp",
        "funds_rate_shock_pp",
    ],
)

assumptions.index.name = "scenario"

assumptions["unemployment_sensitivity"] = (
    UNEMPLOYMENT_SENSITIVITY
)
assumptions["inflation_sensitivity"] = (
    INFLATION_SENSITIVITY
)
assumptions["rate_pass_through"] = RATE_PASS_THROUGH
assumptions["average_balance_ratio"] = AVERAGE_BALANCE_RATIO

assumptions.to_csv(OUT / "stress_assumptions.csv")

colors = [
    "#00897B",
    "#164B73",
    "#C47D13",
    "#B83E50",
]

charts = [
    (
        "expected_loss",
        "Expected Credit Loss",
        "Expected loss ($ millions)",
        "15_stressed_expected_loss",
        1e6,
    ),
    (
        "contribution",
        "Portfolio Contribution Under Stress",
        "Contribution ($ millions)",
        "16_stressed_contribution",
        1e6,
    ),
    (
        "expected_loss_rate_pct",
        "Expected Loss Rate Under Stress",
        "Expected loss rate (%)",
        "17_stressed_loss_rate",
        1,
    ),
    (
        "incremental_loss",
        "Incremental Credit Loss vs Baseline",
        "Incremental loss ($ millions)",
        "18_incremental_loss",
        1e6,
    ),
]

for column, title, ylabel, filename, scale in charts:

    fig, ax = plt.subplots(figsize=(11, 6))

    values = report[column] / scale

    bars = ax.bar(
        report["scenario"],
        values,
        color=colors,
        width=0.65,
    )

    ax.bar_label(
        bars,
        fmt="%.2f",
        padding=5,
        fontsize=11,
    )

    ax.axhline(0, color="#333333", linewidth=0.8)
    ax.set_title(
        f"CreditIQ | {title}",
        fontsize=16,
        fontweight="bold",
    )

    ax.set_ylabel(ylabel)
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)
    ax.margins(y=0.18)

    fig.text(
        0.5, 0.01,
        "Illustrative sensitivity analysis • 2014 historical portfolio",
        ha="center",
        fontsize=9,
        color="gray",
    )

    fig.tight_layout(rect=[0, 0.04, 1, 1])

    fig.savefig(
        FIG / f"{filename}.png",
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)

print("\nSTRESS TEST RESULTS")
print("=" * 75)

summary = report[[
    "scenario",
    "expected_loss",
    "expected_loss_rate_pct",
    "incremental_loss",
    "contribution",
    "return_on_funded_pct",
]].copy()

for col in [
    "expected_loss",
    "incremental_loss",
    "contribution",
]:
    summary[col] = summary[col] / 1e6

print("\nMonetary values in USD millions\n")
print(summary.round(4).to_string(index=False))

print("\nVALIDATION CHECKS")
print("Scenario count: PASSED")
print("Monthly scenario count: PASSED")
print("Baseline reconciliation: PASSED")
print("Loss ordering: PASSED")
print("Contribution ordering: PASSED")

print("\nPORTFOLIO STRESS TESTING COMPLETED")
