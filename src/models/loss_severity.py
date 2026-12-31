"""
CreditIQ — Historical LGD and EAD Proxy Estimation
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from sqlalchemy import text

from src.database.connection import get_engine


ROOT = Path(__file__).resolve().parents[2]

OUTPUT = ROOT / "outputs" / "finance"

OUTPUT.mkdir(parents=True, exist_ok=True)


def load_config():

    with (
        ROOT / "config" / "financial_assumptions.yaml"
    ).open(encoding="utf-8") as file:

        return yaml.safe_load(file)


def fico_segment(series):

    return pd.cut(
        series,
        bins=[-np.inf, 670, 700, 740, 800, np.inf],
        labels=[
            "Below 670",
            "670-699",
            "700-739",
            "740-799",
            "800+"
        ],
        right=False
    ).astype("string").fillna("Unknown")


def calculate_historical_loss(df):

    df = df.copy()

    required = [
        "funded_amount",
        "principal_received",
        "recoveries",
        "collection_recovery_fee"
    ]

    for col in required:

        df[col] = pd.to_numeric(
            df[col], errors="raise"
        ).astype(float)

    if df[required].isna().any().any():
        raise ValueError(
            "Missing historical repayment measures"
        )

    if not np.isfinite(df[required].to_numpy()).all():
        raise ValueError("Non-finite monetary values")

    if (df["funded_amount"] <= 0).any():
        raise ValueError("Invalid funded amount")

    if (df[required] < 0).any().any():
        raise ValueError("Negative monetary values")

    df["ead_proxy"] = (
        df["funded_amount"]
        - df["principal_received"]
    ).clip(lower=0)

    df["net_recoveries"] = (
        df["recoveries"]
        - df["collection_recovery_fee"]
    )

    df["net_loss_uncapped"] = (
        df["ead_proxy"]
        - df["net_recoveries"]
    )

    df["net_credit_loss"] = (
        df["net_loss_uncapped"]
        .clip(lower=0, upper=df["ead_proxy"])
    )

    df["loss_capped_flag"] = (
        df["net_loss_uncapped"]
        != df["net_credit_loss"]
    ).astype(int)

    df["fico_segment"] = fico_segment(
        df["fico_midpoint"]
    )

    return df


def estimate_parameters(df):

    funded = float(df["funded_amount"].sum())

    exposure = float(df["ead_proxy"].sum())

    losses = float(df["net_credit_loss"].sum())

    if funded <= 0 or exposure <= 0:
        raise ValueError(
            "Insufficient historical exposure"
        )

    return {
        "default_count": int(len(df)),
        "funded_amount": funded,
        "exposure_proxy": exposure,
        "net_credit_loss": losses,
        "ead_ratio": exposure / funded,
        "lgd_proxy": losses / exposure,
        "loss_given_chargeoff_ratio": losses / funded,
        "capped_records": int(
            df["loss_capped_flag"].sum()
        )
    }


def main():

    config = load_config()

    population = config["population"]

    engine = get_engine()

    query = text("""
        SELECT
            f.loan_id AS id,
            f.funded_amount,
            f.principal_received,
            f.recoveries,
            f.collection_recovery_fee,
            f.fico_midpoint

        FROM core.fact_loans f

        JOIN core.dim_date d
            ON f.issue_date_key = d.date_key

        WHERE f.default_flag = 1
        AND f.term_months = :term
        AND d.full_date >= CAST(:start AS DATE)
        AND d.full_date < CAST(:end AS DATE)
    """)

    try:

        with engine.connect() as conn:

            df = pd.read_sql(
                query,
                conn,
                params={
                    "term": population["term_months"],
                    "start": population["training_start"],
                    "end": population["training_end"]
                }
            )

    finally:

        engine.dispose()

    if df.empty:
        raise ValueError("No historical charge-offs")

    if df["id"].duplicated().any():
        raise ValueError("Duplicate historical loans")

    historical = calculate_historical_loss(df)

    overall = estimate_parameters(historical)

    segments = []

    minimum = config["risk"][
        "minimum_segment_defaults"
    ]

    for name, group in historical.groupby(
        "fico_segment",
        observed=True
    ):

        if (
            len(group) >= minimum
            and group["ead_proxy"].sum() > 0
        ):

            parameters = estimate_parameters(group)

            source = "segment"

        else:

            parameters = overall.copy()

            source = "portfolio_fallback"

        segments.append({

            "fico_segment": name,

            "segment_defaults": int(len(group)),

            "ead_ratio": parameters["ead_ratio"],

            "lgd_proxy": parameters["lgd_proxy"],

            "parameter_source": source
        })

    segment_table = pd.DataFrame(segments)

    segment_table.to_csv(
        OUTPUT / "historical_lgd_ead.csv",
        index=False
    )

    with (
        OUTPUT / "historical_loss_summary.json"
    ).open("w", encoding="utf-8") as file:

        json.dump(overall, file, indent=4)

    historical.to_parquet(
        OUTPUT / "historical_loss_records.parquet",
        index=False,
        compression="zstd"
    )

    print("\nHISTORICAL LOSS ESTIMATION")
    print("=" * 65)

    print(json.dumps(overall, indent=4))

    print("\nFICO SEGMENT PARAMETERS")

    print(
        segment_table.round(5).to_string(
            index=False
        )
    )

    print("\nLGD AND EAD PROXY ESTIMATION COMPLETED")


if __name__ == "__main__":
    main()
