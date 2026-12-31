"""
CreditIQ — Portfolio Profitability Scenarios
"""

from pathlib import Path

import pandas as pd
import yaml


ROOT = Path(__file__).resolve().parents[2]

OUTPUT = ROOT / "outputs" / "finance"


def calculate_profitability(df, assumptions):

    result = df.copy()

    if result[
        ["interest_received", "late_fees_received"]
    ].isna().any().any():

        raise ValueError("Missing revenue values")

    years = result["term_months"] / 12

    result["average_balance_proxy"] = (
        result["funded_amount"]
        * assumptions["average_balance_ratio"]
    )

    result["gross_revenue"] = (
        result["interest_received"]
        + result["late_fees_received"]
    )

    result["funding_cost"] = (
        result["average_balance_proxy"]
        * assumptions["annual_funding_cost"]
        * years
    )

    result["servicing_cost"] = (
        result["average_balance_proxy"]
        * assumptions["annual_servicing_cost"]
        * years
    )

    result["acquisition_cost"] = (
        assumptions["acquisition_cost"]
    )

    result["total_operating_cost"] = (
        result["funding_cost"]
        + result["servicing_cost"]
        + result["acquisition_cost"]
    )

    result["pre_loss_contribution"] = (
        result["gross_revenue"]
        - result["total_operating_cost"]
    )

    result["expected_loss_adjusted_contribution"] = (
        result["pre_loss_contribution"]
        - result["expected_loss"]
    )

    result["realized_loss_adjusted_contribution"] = (
        result["pre_loss_contribution"]
        - result["realized_loss_proxy"]
    )

    result["return_on_funded_pct"] = (
        result["realized_loss_adjusted_contribution"]
        / result["funded_amount"] * 100
    )

    return result


def main():

    df = pd.read_parquet(
        OUTPUT / "loan_expected_loss.parquet"
    )

    config = yaml.safe_load(
        (
            ROOT / "config" / "financial_assumptions.yaml"
        ).read_text()
    )

    summaries = []

    for scenario, assumptions in (
        config["scenarios"].items()
    ):

        result = calculate_profitability(
            df, assumptions
        )

        result["scenario"] = scenario

        funded = result["funded_amount"].sum()

        contribution = result[
            "realized_loss_adjusted_contribution"
        ].sum()

        summaries.append({

            "scenario": scenario,

            "loans": len(result),

            "total_funded": funded,

            "gross_revenue": result[
                "gross_revenue"
            ].sum(),

            "funding_cost": result[
                "funding_cost"
            ].sum(),

            "servicing_cost": result[
                "servicing_cost"
            ].sum(),

            "acquisition_cost": result[
                "acquisition_cost"
            ].sum(),

            "expected_loss": result[
                "expected_loss"
            ].sum(),

            "realized_loss_proxy": result[
                "realized_loss_proxy"
            ].sum(),

            "expected_loss_adjusted_contribution":
                result[
                    "expected_loss_adjusted_contribution"
                ].sum(),

            "realized_loss_adjusted_contribution":
                contribution,

            "return_on_funded_pct":
                contribution / funded * 100,

            "positive_contribution_loans": int(
                result[
                    "realized_loss_adjusted_contribution"
                ].gt(0).sum()
            )
        })

        grade_report = result.groupby(
            "grade",
            dropna=False
        ).agg(

            loans=("id", "count"),

            funded=("funded_amount", "sum"),

            revenue=("gross_revenue", "sum"),

            operating_cost=(
                "total_operating_cost", "sum"
            ),

            expected_loss=("expected_loss", "sum"),

            realized_loss=(
                "realized_loss_proxy", "sum"
            ),

            contribution=(
                "realized_loss_adjusted_contribution",
                "sum"
            )

        ).reset_index()

        grade_report["return_pct"] = (
            grade_report["contribution"]
            / grade_report["funded"] * 100
        )

        grade_report.to_csv(
            OUTPUT / f"profitability_{scenario}_by_grade.csv",
            index=False
        )

        result.to_parquet(
            OUTPUT / f"profitability_{scenario}.parquet",
            index=False,
            compression="zstd"
        )

    comparison = pd.DataFrame(summaries)

    comparison.to_csv(
        OUTPUT / "profitability_scenarios.csv",
        index=False
    )

    print("\nCREDITIQ PROFITABILITY ANALYSIS")
    print("=" * 75)

    print(
        comparison.set_index("scenario")
        .T.round(2).to_string()
    )

    print("\nPROFITABILITY ANALYSIS COMPLETED")


if __name__ == "__main__":
    main()
