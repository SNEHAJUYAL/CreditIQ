"""
CreditIQ — Expected Credit Loss Analysis
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from sqlalchemy import text

from src.database.connection import get_engine

from src.models.loss_severity import (
    calculate_historical_loss,
    fico_segment
)


ROOT = Path(__file__).resolve().parents[2]

OUTPUT = ROOT / "outputs" / "finance"

MODELS = ROOT / "outputs" / "models"


def calculate_expected_loss(df):

    df = df.copy()

    for col in [
        "charge_off_probability",
        "lgd_proxy",
        "ead_ratio"
    ]:

        if not df[col].between(0, 1).fillna(False).all():
            raise ValueError(f"Invalid {col}")

    if not df["funded_amount"].gt(0).fillna(False).all():
        raise ValueError("Invalid funded amount")

    df["estimated_ead"] = (
        df["funded_amount"]
        * df["ead_ratio"]
    )

    df["expected_loss"] = (
        df["charge_off_probability"]
        * df["lgd_proxy"]
        * df["estimated_ead"]
    )

    df["expected_loss_rate"] = (
        df["expected_loss"]
        / df["funded_amount"]
    )

    return df


def main():

    predictions = pd.read_parquet(
        MODELS / "final_test_predictions.parquet"
    )

    segments = pd.read_csv(
        OUTPUT / "historical_lgd_ead.csv"
    )

    overall = json.loads(
        (
            OUTPUT / "historical_loss_summary.json"
        ).read_text()
    )

    engine = get_engine()

    query = text("""
        SELECT
            f.loan_id AS id,
            f.funded_amount,
            f.fico_midpoint,
            f.interest_rate,
            f.term_months,
            f.principal_received,
            f.interest_received,
            f.late_fees_received,
            f.recoveries,
            f.collection_recovery_fee,
            f.default_flag AS database_target,
            g.grade

        FROM core.fact_loans f

        JOIN core.dim_date d
            ON f.issue_date_key = d.date_key

        LEFT JOIN core.dim_credit_grade g
            ON f.grade_key = g.grade_key

        WHERE d.year = 2014
        AND f.term_months = 36
        AND f.is_resolved = TRUE
    """)

    try:

        with engine.connect() as conn:

            loans = pd.read_sql(query, conn)

    finally:

        engine.dispose()

    predictions["id"] = predictions["id"].astype(str)
    loans["id"] = loans["id"].astype(str)

    df = predictions.merge(
        loans,
        on="id",
        how="inner",
        validate="one_to_one"
    )

    if len(df) != 162570 or len(loans) != len(df):
        raise ValueError("Loan reconciliation failed")

    if not df["default_flag"].eq(
        df["database_target"]
    ).all():
        raise ValueError("Database target mismatch")

    df["fico_segment"] = fico_segment(
        df["fico_midpoint"]
    )

    df = df.merge(
        segments[
            [
                "fico_segment",
                "ead_ratio",
                "lgd_proxy",
                "parameter_source"
            ]
        ],
        on="fico_segment",
        how="left",
        validate="many_to_one"
    )

    df["ead_ratio"] = df["ead_ratio"].fillna(
        overall["ead_ratio"]
    )

    df["lgd_proxy"] = df["lgd_proxy"].fillna(
        overall["lgd_proxy"]
    )

    df["parameter_source"] = (
        df["parameter_source"]
        .fillna("portfolio_fallback")
    )

    # Calculate expected losses before evaluating outcomes.

    df = calculate_expected_loss(df)

    # Realized loss proxies are used only for evaluation.

    df["realized_loss_proxy"] = 0.0

    defaults = df["default_flag"].eq(1)

    observed = calculate_historical_loss(
        df.loc[defaults]
    )

    df.loc[
        defaults, "realized_loss_proxy"
    ] = observed["net_credit_loss"]

    df["loss_error"] = (
        df["expected_loss"]
        - df["realized_loss_proxy"]
    )

    total_funded = float(df["funded_amount"].sum())

    expected = float(df["expected_loss"].sum())

    realized = float(
        df["realized_loss_proxy"].sum()
    )

    summary = {

        "total_loans": len(df),

        "total_funded": round(total_funded, 2),

        "total_expected_loss": round(expected, 2),

        "total_realized_loss_proxy": round(
            realized, 2
        ),

        "expected_loss_rate_pct": round(
            expected / total_funded * 100, 4
        ),

        "realized_loss_rate_pct": round(
            realized / total_funded * 100, 4
        ),

        "portfolio_loss_error": round(
            expected - realized, 2
        ),

        "relative_loss_error_pct": round(
            (expected - realized) / realized * 100,
            4
        ) if realized else None,

        "mean_lgd_proxy_pct": round(
            df["lgd_proxy"].mean() * 100, 4
        ),

        "mean_ead_ratio_pct": round(
            df["ead_ratio"].mean() * 100, 4
        )
    }

    df.to_parquet(
        OUTPUT / "loan_expected_loss.parquet",
        index=False,
        compression="zstd"
    )

    for column in [
        "grade",
        "risk_decile",
        "fico_segment"
    ]:

        report = df.groupby(
            column,
            observed=True,
            dropna=False
        ).agg(

            loans=("id", "count"),

            funded_amount=("funded_amount", "sum"),

            expected_loss=("expected_loss", "sum"),

            realized_loss_proxy=(
                "realized_loss_proxy", "sum"
            ),

            average_probability=(
                "charge_off_probability", "mean"
            ),

            average_lgd=("lgd_proxy", "mean")

        ).reset_index()

        report["expected_loss_rate_pct"] = (
            report["expected_loss"]
            / report["funded_amount"] * 100
        )

        report["realized_loss_rate_pct"] = (
            report["realized_loss_proxy"]
            / report["funded_amount"] * 100
        )

        report.to_csv(
            OUTPUT / f"expected_loss_by_{column}.csv",
            index=False
        )

    with (
        OUTPUT / "expected_loss_summary.json"
    ).open("w", encoding="utf-8") as file:

        json.dump(summary, file, indent=4)

    print("\nCREDITIQ EXPECTED CREDIT LOSS")
    print("=" * 70)

    print(json.dumps(summary, indent=4))

    print("\nEXPECTED LOSS CALCULATION COMPLETED")


if __name__ == "__main__":
    main()
