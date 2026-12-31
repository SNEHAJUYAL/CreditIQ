"""
CreditIQ — Financial Feature Engineering

Creates origination-time financial and credit risk
features without using future repayment information.
"""

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_DIR = ROOT / "outputs"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def safe_divide(numerator, denominator):

    numerator = pd.to_numeric(
        numerator, errors="coerce"
    )

    denominator = pd.to_numeric(
        denominator, errors="coerce"
    )

    valid = (
        denominator.gt(0)
        & np.isfinite(denominator)
        & np.isfinite(numerator)
    )

    return numerator.div(
        denominator.where(valid)
    ).replace([np.inf, -np.inf], np.nan)


def engineer_features(df):

    if df.empty:
        raise ValueError("Dataset is empty")

    df = df.copy()

    required = {
        "loan_amnt",
        "annual_inc",
        "installment",
        "fico_range_low",
        "fico_range_high",
        "issue_d",
        "earliest_cr_line",
        "dti",
        "revol_util",
        "delinq_2yrs",
        "inq_last_6mths"
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing columns: {sorted(missing)}"
        )

    # 1. Credit score

    fico_low = pd.to_numeric(
        df["fico_range_low"], errors="coerce"
    )

    fico_high = pd.to_numeric(
        df["fico_range_high"], errors="coerce"
    )

    valid_fico = (
        fico_low.ge(300)
        & fico_high.le(850)
        & fico_low.le(fico_high)
    )

    df["fico_midpoint"] = (
        (fico_low + fico_high) / 2
    ).where(valid_fico)

    # 2. Credit history

    issue = pd.to_datetime(
        df["issue_d"], errors="coerce"
    )

    earliest = pd.to_datetime(
        df["earliest_cr_line"], errors="coerce"
    )

    months = (
        (issue.dt.year - earliest.dt.year) * 12
        + issue.dt.month
        - earliest.dt.month
    )

    df["credit_history_years"] = (
        months / 12
    ).where(months.ge(0))

    # 3. Loan affordability

    income = pd.to_numeric(
        df["annual_inc"], errors="coerce"
    )

    loan = pd.to_numeric(
        df["loan_amnt"], errors="coerce"
    )

    installment = pd.to_numeric(
        df["installment"], errors="coerce"
    )

    df["loan_to_income"] = (
        safe_divide(loan, income) * 100
    )

    df["installment_to_income"] = (
        safe_divide(installment, income / 12) * 100
    )

    df["annual_payment_burden"] = (
        installment * 12
    )

    # 4. Revolving credit utilization

    utilization = pd.to_numeric(
        df["revol_util"]
        .astype("string")
        .str.replace("%", "", regex=False),
        errors="coerce"
    )

    df["revolving_utilization"] = utilization.where(
        utilization.ge(0)
        & np.isfinite(utilization)
    )

    # 5. Credit behaviour flags

    delinquencies = pd.to_numeric(
        df["delinq_2yrs"], errors="coerce"
    )

    inquiries = pd.to_numeric(
        df["inq_last_6mths"], errors="coerce"
    )

    df["delinquency_flag"] = (
        delinquencies.gt(0)
        .astype("Int8")
        .where(delinquencies.ge(0))
    )

    df["high_inquiry_flag"] = (
        inquiries.ge(3)
        .astype("Int8")
        .where(inquiries.ge(0))
    )

    # 6. Log transformations

    df["income_log"] = np.log1p(
        income.where(income.gt(0))
    )

    df["loan_amount_log"] = np.log1p(
        loan.where(loan.gt(0))
    )

    # 7. Credit history segmentation

    df["credit_history_band"] = pd.cut(
        df["credit_history_years"],
        bins=[0, 5, 10, 20, np.inf],
        labels=[
            "0-5 years",
            "5-10 years",
            "10-20 years",
            "20+ years"
        ],
        right=False
    )

    # 8. FICO segmentation

    df["fico_band"] = pd.cut(
        df["fico_midpoint"],
        bins=[300, 580, 670, 740, 800, 851],
        labels=[
            "Poor",
            "Fair",
            "Good",
            "Very Good",
            "Exceptional"
        ],
        right=False
    )

    # 9. Debt burden segmentation

    df["dti_band"] = pd.cut(
        df["dti"],
        bins=[0, 10, 20, 30, 40, np.inf],
        labels=[
            "Very Low",
            "Low",
            "Moderate",
            "High",
            "Very High"
        ],
        right=False
    )

    return df


def generate_feature_report(original, engineered):

    new_columns = [
        col for col in engineered.columns
        if col not in original.columns
    ]

    profiles = {}

    for column in new_columns:

        series = engineered[column]

        profiles[column] = {
            "dtype": str(series.dtype),
            "missing_count": int(series.isna().sum()),
            "missing_percent": round(
                series.isna().mean() * 100, 4
            ),
            "unique_values": int(series.nunique())
        }

    return {
        "input_rows": len(original),
        "output_rows": len(engineered),
        "input_columns": original.shape[1],
        "output_columns": engineered.shape[1],
        "new_features": len(new_columns),
        "feature_profiles": profiles
    }


def main():

    logger.info("Starting financial feature engineering")

    original = pd.read_parquet(
        PROCESSED_DIR / "accepted_loans_labeled.parquet"
    )

    engineered = engineer_features(original)

    report = generate_feature_report(
        original, engineered
    )

    engineered.to_parquet(
        PROCESSED_DIR / "accepted_loans_features.parquet",
        index=False,
        compression="snappy"
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with (
        OUTPUT_DIR / "feature_report.json"
    ).open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    print("\n" + "=" * 70)
    print("CREDITIQ FEATURE ENGINEERING REPORT")
    print("=" * 70)

    for key, value in report.items():
        if not isinstance(value, dict):
            print(f"{key:30}: {value}")

    profiles = pd.DataFrame(
        report["feature_profiles"]
    ).T

    print("\nFEATURE PROFILES")
    print(profiles.to_string())

    logger.info("Feature engineering completed")


if __name__ == "__main__":
    main()
