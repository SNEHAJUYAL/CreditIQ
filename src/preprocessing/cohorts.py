"""
CreditIQ — Loan Vintage and Cohort Analysis
"""

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_DIR = ROOT / "outputs"


def analyze_cohorts(df):

    df = df.copy()

    df["issue_d"] = pd.to_datetime(
        df["issue_d"], errors="coerce"
    )

    if df["issue_d"].isna().any():
        raise ValueError("Invalid loan origination dates")

    df["issue_year"] = df["issue_d"].dt.year

    df["issue_quarter"] = (
        df["issue_d"].dt.to_period("Q").astype(str)
    )

    def summarize(group_columns):

        result = df.groupby(
            group_columns,
            observed=True,
            dropna=False
        ).agg(
            total_loans=("id", "count"),
            total_originations=("loan_amnt", "sum"),
            resolved_loans=("is_resolved", "sum"),
            charged_off=("default_flag", "sum"),
            average_loan_amount=("loan_amnt", "mean"),
            average_fico=("fico_midpoint", "mean")
        ).reset_index()

        result["unresolved_loans"] = (
            result["total_loans"]
            - result["resolved_loans"]
        )

        result["resolution_rate_pct"] = (
            result["resolved_loans"]
            / result["total_loans"] * 100
        )

        result["charge_off_rate_pct"] = (
            result["charged_off"]
            / result["resolved_loans"].where(
                result["resolved_loans"].gt(0)
            ) * 100
        )

        return result.round(4)

    return (
        summarize(["issue_year"]),
        summarize(["issue_quarter"]),
        summarize(["issue_year", "term_months"])
    )


def main():

    df = pd.read_parquet(
        PROCESSED_DIR / "accepted_loans_features.parquet"
    )

    yearly, quarterly, term = analyze_cohorts(df)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    yearly.to_csv(
        OUTPUT_DIR / "yearly_vintage_analysis.csv",
        index=False
    )

    quarterly.to_csv(
        OUTPUT_DIR / "quarterly_vintage_analysis.csv",
        index=False
    )

    term.to_csv(
        OUTPUT_DIR / "term_vintage_analysis.csv",
        index=False
    )

    print("\nCREDITIQ VINTAGE ANALYSIS")
    print("=" * 80)

    print("\nOrigination date range:")
    print(df["issue_d"].min(), df["issue_d"].max())

    print("\nYEARLY COHORTS")
    print(yearly.to_string(index=False))

    print("\nYEAR AND TERM COHORTS")
    print(term.to_string(index=False))

    print("\nCohort reports generated successfully.")


if __name__ == "__main__":
    main()
