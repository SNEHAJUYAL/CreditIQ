"""
CreditIQ — Target Variable Engineering

Creates binary charge-off labels while preserving
unresolved loans for portfolio monitoring.
"""

import json
import logging
from pathlib import Path

import pandas as pd
import yaml


ROOT = Path(__file__).resolve().parents[2]

CONFIG_PATH = ROOT / "config" / "cleaning_rules.yaml"
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_DIR = ROOT / "outputs"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def load_config():
    with CONFIG_PATH.open(encoding="utf-8") as file:
        return yaml.safe_load(file)


def create_target(df, config):

    if df.empty:
        raise ValueError("Dataset is empty")

    df = df.copy()

    target_config = config["target"]

    source = target_config["source"]
    target = target_config["column"]
    mapping = target_config["mapping"]

    if source not in df.columns:
        raise ValueError(f"Missing target source: {source}")

    if set(mapping.values()) != {0, 1}:
        raise ValueError("Target mapping must contain 0 and 1")

    status = df[source].astype("string").str.strip()

    if status.isna().any() or status.eq("").any():
        raise ValueError("Missing loan status")

    df[target] = status.map(mapping).astype("Int8")

    df["is_resolved"] = (
        df[target].notna().astype("int8")
    )

    df["model_eligible"] = (
        df[target].notna()
    )

    df["outcome_category"] = "Unresolved"

    df.loc[
        df[target].eq(0).fillna(False),
        "outcome_category"
    ] = "Non-default"

    df.loc[
        df[target].eq(1).fillna(False),
        "outcome_category"
    ] = "Default"

    return df


def generate_target_summary(df):

    total = len(df)

    resolved = int(df["is_resolved"].sum())

    defaults = int(
        df["default_flag"].eq(1).sum()
    )

    non_defaults = int(
        df["default_flag"].eq(0).sum()
    )

    unresolved = total - resolved

    return {
        "total_loans": total,
        "resolved_loans": resolved,
        "unresolved_loans": unresolved,
        "default_loans": defaults,
        "non_default_loans": non_defaults,
        "eligible_model_records": int(
            df["model_eligible"].sum()
        ),
        "charge_off_rate_percent": round(
            defaults / resolved * 100, 4
        ) if resolved else None,
        "resolution_rate_percent": round(
            resolved / total * 100, 4
        ) if total else None,
        "loan_status_distribution": {
            str(key): int(value)
            for key, value in
            df["loan_status"].value_counts().items()
        },
        "target_definition": {
            "0": "Fully Paid",
            "1": "Charged Off",
            "null": "Unresolved or unmapped"
        }
    }


def main():

    logger.info("Starting target engineering")

    config = load_config()

    df = pd.read_parquet(
        PROCESSED_DIR / "accepted_loans_clean.parquet"
    )

    df = create_target(df, config)

    summary = generate_target_summary(df)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    df.to_parquet(
        PROCESSED_DIR / "accepted_loans_labeled.parquet",
        index=False,
        compression="snappy"
    )

    resolved = df.loc[df["model_eligible"]].copy()

    resolved.to_parquet(
        PROCESSED_DIR / "resolved_loans_labeled.parquet",
        index=False,
        compression="snappy"
    )

    with (
        OUTPUT_DIR / "target_distribution.json"
    ).open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4)

    print("\n" + "=" * 70)
    print("CREDITIQ TARGET ENGINEERING REPORT")
    print("=" * 70)

    for key, value in summary.items():
        if not isinstance(value, dict):
            print(f"{key:35}: {value}")

    print("\nTARGET DISTRIBUTION")
    print(df["default_flag"].value_counts(dropna=False))

    print("\nOUTCOME DISTRIBUTION")
    print(df["outcome_category"].value_counts())

    logger.info("Target engineering completed")


if __name__ == "__main__":
    main()
