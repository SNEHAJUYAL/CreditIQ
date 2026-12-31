"""
CreditIQ — Data Cleaning Engine
Version: 1.0

Responsibilities:
- Load cleaning configuration
- Load Lending Club data
- Validate and normalize numeric fields
- Identify anomalies
- Preserve raw values
- Generate cleaning audit reports
- Export cleaned data
"""

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import yaml


ROOT = Path(__file__).resolve().parents[2]

CONFIG_PATH = ROOT / "config" / "cleaning_rules.yaml"
OUTPUT_DIR = ROOT / "outputs"
PROCESSED_DIR = ROOT / "data" / "processed"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def load_config() -> dict:
    """Load cleaning configuration."""

    with CONFIG_PATH.open(encoding="utf-8") as file:
        config = yaml.safe_load(file)

    logger.info("Cleaning configuration loaded")

    return config


def load_data(sample_size=None) -> pd.DataFrame:
    """Load the accepted loans dataset."""

    files = list(
        (ROOT / "data").rglob(
            "accepted_2007_to_2018Q4.csv.gz"
        )
    )

    if not files:
        raise FileNotFoundError(
            "Accepted loans dataset not found"
        )

    if len(files) > 1:
        raise RuntimeError(
            "Multiple accepted loan datasets found"
        )

    logger.info("Loading dataset: %s", files[0].name)

    df = pd.read_csv(
        files[0],
        nrows=sample_size,
        low_memory=False,
        dtype={"id": "string"}
    )

    logger.info(
        "Loaded %s rows and %s columns",
        *df.shape
    )

    return df


def clean_data(
    df: pd.DataFrame,
    config: dict
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Apply configured cleaning rules."""

    if df.empty:
        raise ValueError("Dataset is empty")

    df = df.copy()

    audit = []

    required = {
        "id",
        "loan_amnt",
        "annual_inc",
        "dti",
        "term",
        "issue_d",
        "earliest_cr_line",
        "loan_status"
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    def record(column, action, count):
        audit.append({
            "column": column,
            "action": action,
            "affected_rows": int(count)
        })

    # 1. Validate identifiers
    df["id"] = df["id"].astype("string").str.strip()

    invalid_id = (
        df["id"].isna()
        | df["id"].eq("").fillna(False)
    )

    duplicate_id = df["id"].duplicated(keep=False)

    if invalid_id.any() or duplicate_id.any():
        raise ValueError(
            "Critical failure: invalid or duplicate IDs"
        )

    record("id", "validate_identifier", 0)

    # 2. Apply configured numeric rules
    for column, rule in config["numeric_validation"].items():

        if column not in df.columns:
            raise ValueError(f"Missing column: {column}")

        df[f"{column}_raw"] = df[column].copy()

        numeric = pd.to_numeric(
            df[column],
            errors="coerce"
        )

        invalid = numeric.isna() | ~np.isfinite(numeric)

        if "minimum_exclusive" in rule:
            invalid |= numeric.le(rule["minimum_exclusive"])

        if "minimum" in rule:
            invalid |= numeric.lt(rule["minimum"])

        if "maximum" in rule:
            invalid |= numeric.gt(rule["maximum"])

        df[column] = numeric

        df[f"{column}_anomaly_flag"] = invalid.astype("int8")

        action = rule["invalid_action"]

        if action == "flag_and_set_missing":
            df.loc[invalid, column] = np.nan

        elif action == "quarantine":
            if invalid.any():
                raise ValueError(
                    f"Critical failure: {column} has "
                    f"{invalid.sum()} invalid records"
                )

        elif action != "flag":
            raise ValueError(
                f"Unsupported cleaning action: {action}"
            )

        record(column, action, invalid.sum())

    # 3. Normalize loan term
    df["term_raw"] = df["term"].copy()

    df["term_months"] = pd.to_numeric(
        df["term"]
        .astype("string")
        .str.extract(r"^\s*(36|60)\s*months?\s*$")[0],
        errors="coerce"
    ).astype("Int64")

    invalid_term = df["term_months"].isna()

    if invalid_term.any():
        raise ValueError("Critical failure: invalid loan term")

    record("term", "normalize_months", len(df))

    # 4. Normalize dates
    for column in config["date_columns"]:

        df[f"{column}_raw"] = df[column].copy()

        df[column] = pd.to_datetime(
            df[column],
            format="%b-%Y",
            errors="coerce"
        )

        invalid_dates = df[column].isna()

        df[f"{column}_missing_flag"] = (
            invalid_dates.astype("int8")
        )

        record(
            column,
            "parse_date_invalid_count",
            invalid_dates.sum()
        )

    # 5. Normalize loan status
    df["loan_status"] = (
        df["loan_status"]
        .astype("string")
        .str.strip()
    )

    invalid_status = (
        df["loan_status"].isna()
        | df["loan_status"].eq("").fillna(False)
    )

    if invalid_status.any():
        raise ValueError("Critical failure: missing loan status")

    record("loan_status", "normalize_status", len(df))

    # 6. Preserve every loan for portfolio analysis
    audit_df = pd.DataFrame(audit)

    return df, audit_df


def generate_report(
    raw: pd.DataFrame,
    cleaned: pd.DataFrame,
    audit: pd.DataFrame
) -> dict:
    """Generate cleaning summary."""

    return {
        "dataset": "accepted_loans",
        "input_rows": int(len(raw)),
        "output_rows": int(len(cleaned)),
        "input_columns": int(raw.shape[1]),
        "output_columns": int(cleaned.shape[1]),
        "rows_removed": int(len(raw) - len(cleaned)),
        "duplicate_ids": int(
            cleaned["id"].duplicated().sum()
        ),
        "dti_anomalies": int(
            cleaned["dti_anomaly_flag"].sum()
        ),
        "income_anomalies": int(
            cleaned["annual_inc_anomaly_flag"].sum()
        ),
        "missing_issue_dates": int(
            cleaned["issue_d"].isna().sum()
        ),
        "missing_credit_dates": int(
            cleaned["earliest_cr_line"].isna().sum()
        ),
        "audit_entries": int(len(audit)),
        "status": "COMPLETED"
    }


def save_outputs(cleaned, audit, report):
    """Export cleaned data and audit artifacts."""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    parquet_path = (
        PROCESSED_DIR / "accepted_loans_clean.parquet"
    )

    cleaned.to_parquet(
        parquet_path,
        index=False,
        compression="snappy"
    )

    audit.to_csv(
        OUTPUT_DIR / "cleaning_audit.csv",
        index=False
    )

    with (
        OUTPUT_DIR / "cleaning_report.json"
    ).open("w", encoding="utf-8") as file:

        json.dump(report, file, indent=4)

    logger.info("Cleaned dataset saved: %s", parquet_path)
    logger.info("Cleaning audit saved")
    logger.info("Cleaning report saved")


def main():

    logger.info("Starting CreditIQ cleaning pipeline")

    config = load_config()

    raw = load_data(
        config["processing"]["sample_size"]
    )

    cleaned, audit = clean_data(raw, config)

    report = generate_report(
        raw,
        cleaned,
        audit
    )

    save_outputs(cleaned, audit, report)

    print("\n" + "=" * 75)
    print("CREDITIQ DATA CLEANING REPORT")
    print("=" * 75)

    for key, value in report.items():
        print(f"{key.replace('_', ' ').title():30}: {value}")

    print("\nCLEANING AUDIT")
    print("=" * 75)

    print(audit.to_string(index=False))

    logger.info("Cleaning pipeline completed")


if __name__ == "__main__":
    main()
