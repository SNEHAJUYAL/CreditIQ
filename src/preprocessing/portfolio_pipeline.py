"""
CreditIQ — Full Portfolio Processing Pipeline v1.0
"""

import json
import logging
import shutil
import sqlite3
import time

from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.preprocessing.sanitize import sanitize_batch

from src.preprocessing.cleaning import (
    load_config,
    clean_data
)

from src.preprocessing.target import create_target

from src.preprocessing.features import engineer_features

from src.preprocessing.leakage import (
    load_policy,
    get_features
)

from src.database.load_staging import COLUMN_MAPPING


ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data"
OUTPUTS = ROOT / "outputs"

FINAL = DATA / "processed" / "full"
STAGING = DATA / "processed" / "portfolio_staging"

BATCH_SIZE = 50000

EXPECTED_RAW = 2260701
EXPECTED_LOANS = 2260668
EXPECTED_EXCLUDED = 33


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


TEXT_COLUMNS = {
    "id",
    "grade",
    "sub_grade",
    "purpose",
    "addr_state",
    "home_ownership",
    "emp_length",
    "application_type",
    "verification_status",
    "loan_status",
    "outcome_category",
    "fico_band",
    "credit_history_band",
    "dti_band"
}


INTEGER_COLUMNS = {
    "term_months",
    "default_flag",
    "is_resolved",
    "dti_anomaly_flag",
    "annual_inc_anomaly_flag",
    "delinquency_flag",
    "high_inquiry_flag"
}


def find_source():

    files = list(
        DATA.rglob("accepted_2007_to_2018Q4.csv.gz")
    )

    if len(files) != 1:
        raise RuntimeError(
            f"Expected one source file, found {len(files)}"
        )

    return files[0]


def check_storage():

    free = shutil.disk_usage(ROOT).free / 1024**3

    if free < 5:
        raise RuntimeError(
            f"Low disk space: {free:.2f} GiB"
        )

    return free


def select_columns(df, policy):

    required = set(COLUMN_MAPPING)

    required.update(
        get_features(policy, "application")
    )

    required.update(
        get_features(policy, "post_pricing")
    )

    required.update({
        "model_eligible",
        "is_resolved",
        "fico_band",
        "credit_history_band",
        "dti_band",
        "dti_raw",
        "annual_inc_raw",
        "earliest_cr_line"
    })

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing output columns: {sorted(missing)}"
        )

    return df[sorted(required)].copy()


def normalize_schema(df):

    for column in df.columns:

        if column in TEXT_COLUMNS:

            df[column] = df[column].astype("string")

        elif column in {
            "issue_d", "earliest_cr_line"
        }:

            df[column] = pd.to_datetime(
                df[column],
                errors="raise"
            ).astype("datetime64[us]")

        elif column == "model_eligible":

            df[column] = df[column].astype("boolean")

        elif column in INTEGER_COLUMNS:

            df[column] = pd.to_numeric(
                df[column],
                errors="raise"
            ).astype("Int64")

        else:

            df[column] = pd.to_numeric(
                df[column],
                errors="raise"
            ).astype("Float64")

    return df


def validate_batch(df):

    if df.empty:
        raise ValueError("Empty processed batch")

    if df["id"].isna().any():
        raise ValueError("Missing loan IDs")

    if df["id"].duplicated().any():
        raise ValueError("Duplicate loan IDs")

    if df["issue_d"].isna().any():
        raise ValueError("Missing issue dates")

    if not df["loan_amnt"].gt(0).fillna(False).all():
        raise ValueError("Invalid loan amounts")

    if not df["term_months"].isin([36, 60]).all():
        raise ValueError("Invalid loan terms")

    if not df["default_flag"].dropna().isin([0, 1]).all():
        raise ValueError("Invalid target values")

    if not df["is_resolved"].eq(
        df["default_flag"].notna().astype(int)
    ).fillna(False).all():
        raise ValueError("Target resolution mismatch")

    if not df["model_eligible"].eq(
        df["default_flag"].notna()
    ).fillna(False).all():
        raise ValueError("Model eligibility mismatch")

    if not df["int_rate"].between(
        0, 100
    ).fillna(False).all():
        raise ValueError("Invalid interest rates")

    if not df["grade"].isin(
        list("ABCDEFG")
    ).all():
        raise ValueError("Invalid credit grades")


def main():

    start = time.perf_counter()

    if FINAL.exists():

        raise FileExistsError(
            "Completed full dataset already exists."
        )

    if STAGING.exists():

        raise FileExistsError(
            "Previous staging directory exists. "
            "Inspect it before restarting."
        )

    source = find_source()

    config = load_config()
    policy = load_policy()

    free = check_storage()

    logger.info("Available storage: %.2f GiB", free)
    logger.info("Source: %s", source.name)

    STAGING.mkdir(parents=True)
    portfolio = STAGING / "portfolio"
    portfolio.mkdir()

    OUTPUTS.mkdir(parents=True, exist_ok=True)

    stats = {
        "raw_rows": 0,
        "excluded_rows": 0,
        "input_rows": 0,
        "output_rows": 0,
        "batches": 0,
        "resolved_loans": 0,
        "unresolved_loans": 0,
        "charged_off": 0,
        "fully_paid": 0,
        "dti_anomalies": 0,
        "income_anomalies": 0,
        "duplicate_ids": 0,
        "total_loan_amount_cents": 0
    }

    registry = STAGING / "id_registry.sqlite"

    conn = sqlite3.connect(registry)

    schema = None

    try:

        conn.execute(
            "CREATE TABLE ids (id TEXT PRIMARY KEY)"
        )

        reader = pd.read_csv(
            source,
            chunksize=BATCH_SIZE,
            low_memory=False,
            dtype={"id": "string"}
        )

        for number, raw in enumerate(reader, start=1):

            check_storage()

            stats["raw_rows"] += len(raw)

            valid, excluded = sanitize_batch(raw)

            stats["excluded_rows"] += len(excluded)

            if not excluded.empty:

                audit_path = STAGING / "excluded_rows.csv"

                excluded.to_csv(
                    audit_path,
                    mode="a",
                    header=not audit_path.exists(),
                    index=False
                )

            if valid.empty:
                continue

            stats["input_rows"] += len(valid)

            cleaned, audit = clean_data(
                valid, config
            )

            try:

                with conn:

                    conn.executemany(
                        "INSERT INTO ids VALUES (?)",
                        ((str(x),) for x in cleaned["id"])
                    )

            except sqlite3.IntegrityError as exc:

                raise ValueError(
                    "Duplicate ID across batches"
                ) from exc

            labeled = create_target(
                cleaned, config
            )

            featured = engineer_features(labeled)

            selected = select_columns(
                featured, policy
            )

            selected = normalize_schema(selected)

            validate_batch(selected)

            table = pa.Table.from_pandas(
                selected,
                preserve_index=False
            )

            if schema is None:

                schema = table.schema

            elif not table.schema.equals(
                schema, check_metadata=False
            ):

                raise ValueError(
                    f"Parquet schema mismatch in batch {number}"
                )

            destination = (
                portfolio / f"part_{number:05d}.parquet"
            )

            pq.write_table(
                table,
                destination,
                compression="zstd",
                compression_level=3
            )

            saved_rows = pq.ParquetFile(
                destination
            ).metadata.num_rows

            if saved_rows != len(selected):
                raise ValueError("Parquet row mismatch")

            stats["batches"] += 1
            stats["output_rows"] += saved_rows

            resolved = int(
                selected["is_resolved"].sum()
            )

            stats["resolved_loans"] += resolved

            stats["unresolved_loans"] += (
                len(selected) - resolved
            )

            stats["charged_off"] += int(
                selected["default_flag"].eq(1).sum()
            )

            stats["fully_paid"] += int(
                selected["default_flag"].eq(0).sum()
            )

            stats["dti_anomalies"] += int(
                selected["dti_anomaly_flag"].sum()
            )

            stats["income_anomalies"] += int(
                selected["annual_inc_anomaly_flag"].sum()
            )

            stats["total_loan_amount_cents"] += int(
                (selected["loan_amnt"] * 100)
                .round()
                .astype("int64")
                .sum()
            )

            audit["batch"] = number

            audit_path = STAGING / "cleaning_audit.csv"

            audit.to_csv(
                audit_path,
                mode="a",
                header=not audit_path.exists(),
                index=False
            )

            progress = (
                stats["raw_rows"] / EXPECTED_RAW * 100
            )

            elapsed = time.perf_counter() - start

            logger.info(
                "Batch %s | %s loans | %.2f%% | %.1f sec",
                number,
                f'{stats["output_rows"]:,}',
                progress,
                elapsed
            )

            del raw, valid, cleaned
            del labeled, featured, selected, table

        unique_ids = conn.execute(
            "SELECT COUNT(*) FROM ids"
        ).fetchone()[0]

    finally:

        conn.close()

    checks = {
        "raw_count": (
            stats["raw_rows"] == EXPECTED_RAW
        ),
        "excluded_count": (
            stats["excluded_rows"] == EXPECTED_EXCLUDED
        ),
        "valid_count": (
            stats["input_rows"] == EXPECTED_LOANS
        ),
        "output_count": (
            stats["output_rows"] == EXPECTED_LOANS
        ),
        "unique_ids": (
            unique_ids == EXPECTED_LOANS
        ),
        "target_balance": (
            stats["resolved_loans"]
            == stats["charged_off"] + stats["fully_paid"]
        ),
        "portfolio_balance": (
            stats["output_rows"]
            == stats["resolved_loans"]
            + stats["unresolved_loans"]
        ),
        "charged_off_count": (
            stats["charged_off"] == 268559
        ),
        "fully_paid_count": (
            stats["fully_paid"] == 1076751
        )
    }

    if not all(checks.values()):

        raise ValueError(
            f"Reconciliation failed: {checks}"
        )

    stats["validation_checks"] = checks

    stats["charge_off_rate_pct"] = round(
        stats["charged_off"]
        / stats["resolved_loans"] * 100,
        4
    )

    stats["processing_seconds"] = round(
        time.perf_counter() - start,
        2
    )

    stats["portfolio_size_mb"] = round(
        sum(
            file.stat().st_size
            for file in portfolio.glob("*.parquet")
        ) / 1024**2,
        2
    )

    stats["status"] = "COMPLETED"

    with (
        STAGING / "processing_summary.json"
    ).open("w", encoding="utf-8") as file:

        json.dump(stats, file, indent=4)

    STAGING.rename(FINAL)

    shutil.copy2(
        FINAL / "processing_summary.json",
        OUTPUTS / "full_processing_summary.json"
    )

    print("\n" + "=" * 70)
    print("CREDITIQ FULL PORTFOLIO PROCESSING REPORT")
    print("=" * 70)

    print(json.dumps(stats, indent=4))

    print("\nFULL PORTFOLIO PROCESSING COMPLETED")


if __name__ == "__main__":
    main()
