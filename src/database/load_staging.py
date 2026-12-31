"""
CreditIQ — PostgreSQL Bulk Staging Loader
"""

import argparse
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from src.database.connection import get_engine


ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"

BATCH_SIZE = 50000

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


COLUMN_MAPPING = {
    "id": "loan_id",
    "issue_d": "issue_date",
    "grade": "grade",
    "sub_grade": "sub_grade",
    "purpose": "purpose",
    "addr_state": "state_code",
    "home_ownership": "home_ownership",
    "emp_length": "employment_length",
    "application_type": "application_type",
    "verification_status": "verification_status",
    "loan_status": "loan_status",
    "outcome_category": "outcome_category",
    "loan_amnt": "loan_amount",
    "funded_amnt": "funded_amount",
    "funded_amnt_inv": "funded_amount_inv",
    "annual_inc": "annual_income",
    "int_rate": "interest_rate",
    "installment": "installment",
    "term_months": "term_months",
    "fico_midpoint": "fico_midpoint",
    "credit_history_years": "credit_history_years",
    "dti": "dti",
    "loan_to_income": "loan_to_income",
    "installment_to_income": "installment_to_income",
    "revolving_utilization": "revolving_utilization",
    "revol_bal": "revolving_balance",
    "open_acc": "open_accounts",
    "total_acc": "total_accounts",
    "delinq_2yrs": "delinquencies_2yrs",
    "inq_last_6mths": "inquiries_6months",
    "pub_rec": "public_records",
    "total_pymnt": "total_payment",
    "total_rec_prncp": "principal_received",
    "total_rec_int": "interest_received",
    "total_rec_late_fee": "late_fees_received",
    "recoveries": "recoveries",
    "collection_recovery_fee": "collection_recovery_fee",
    "out_prncp": "outstanding_principal",
    "default_flag": "default_flag",
    "is_resolved": "is_resolved",
    "dti_anomaly_flag": "dti_anomaly_flag",
    "annual_inc_anomaly_flag": "income_anomaly_flag"
}


TEXT_COLUMNS = [
    "loan_id",
    "grade",
    "sub_grade",
    "purpose",
    "state_code",
    "home_ownership",
    "employment_length",
    "application_type",
    "verification_status",
    "loan_status",
    "outcome_category"
]


INTEGER_COLUMNS = [
    "term_months",
    "open_accounts",
    "total_accounts",
    "delinquencies_2yrs",
    "inquiries_6months",
    "public_records",
    "default_flag",
    "dti_anomaly_flag",
    "income_anomaly_flag"
]


def find_files(mode):

    if mode == "full":

        files = sorted(
            (PROCESSED / "full" / "portfolio")
            .glob("*.parquet")
        )

        if not files:
            raise FileNotFoundError(
                "Full processed dataset not found"
            )

        if not (
            PROCESSED / "full" / "processing_summary.json"
        ).exists():
            raise ValueError("Full processing summary missing")

        return files

    sample = PROCESSED / "accepted_loans_features.parquet"

    if not sample.exists():
        raise FileNotFoundError(sample)

    return [sample]


def prepare_batch(df):

    missing = set(COLUMN_MAPPING) - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing source columns: {sorted(missing)}"
        )

    result = df[
        list(COLUMN_MAPPING)
    ].rename(columns=COLUMN_MAPPING).copy()

    for column in TEXT_COLUMNS:

        result[column] = (
            result[column]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

    required_text = [
        "loan_id",
        "loan_status"
    ]

    for column in required_text:

        if result[column].isna().any():
            raise ValueError(f"Missing {column}")

    for column in [
        "home_ownership",
        "employment_length",
        "application_type",
        "verification_status"
    ]:

        result[column] = result[column].fillna("Unknown")

    result["issue_date"] = pd.to_datetime(
        result["issue_date"],
        errors="coerce"
    ).dt.date

    if result["issue_date"].isna().any():
        raise ValueError("Missing issue dates")

    result["interest_rate"] = (
        result["interest_rate"]
        .astype("string")
        .str.replace("%", "", regex=False)
    )

    for column in result.columns:

        if column in TEXT_COLUMNS:
            continue

        if column in ["issue_date", "is_resolved"]:
            continue

        numeric = pd.to_numeric(
            result[column], errors="coerce"
        )

        numeric = numeric.replace(
            [np.inf, -np.inf], np.nan
        )

        if column in INTEGER_COLUMNS:

            fractional = (
                numeric.notna()
                & numeric.mod(1).ne(0)
            )

            if fractional.any():
                raise ValueError(
                    f"Non-integer values in {column}"
                )

            numeric = numeric.astype("Int64")

        result[column] = numeric

    if not result["is_resolved"].isin([0, 1, True, False]).all():
        raise ValueError("Invalid resolution flag")

    result["is_resolved"] = (
        result["is_resolved"].astype(bool)
    )

    if not result["loan_amount"].gt(0).fillna(False).all():
        raise ValueError("Invalid loan amount")

    if result["loan_id"].duplicated().any():
        raise ValueError("Duplicate loan IDs")

    if not result["default_flag"].dropna().isin([0, 1]).all():
        raise ValueError("Invalid default flag")

    if not result["is_resolved"].eq(
        result["default_flag"].notna()
    ).all():
        raise ValueError("Inconsistent outcome labels")

    return result


def python_value(value):

    if pd.isna(value):
        return None

    if isinstance(value, np.generic):
        return value.item()

    return value


def load(mode):

    files = find_files(mode)

    engine = get_engine()
    connection = engine.raw_connection()

    total_rows = 0
    total_defaults = 0
    total_resolved = 0

    try:

        with connection.cursor() as cursor:

            # Only replaces staging, never core facts.
            cursor.execute("TRUNCATE TABLE staging.loans")

            columns = ", ".join(COLUMN_MAPPING.values())

            copy_sql = (
                f"COPY staging.loans ({columns}) FROM STDIN"
            )

            for file in files:

                logger.info("Loading %s", file.name)

                parquet = pq.ParquetFile(file)

                for batch in parquet.iter_batches(
                    batch_size=BATCH_SIZE,
                    columns=list(COLUMN_MAPPING)
                ):

                    frame = prepare_batch(
                        batch.to_pandas()
                    )

                    with cursor.copy(copy_sql) as copy:

                        for row in frame.itertuples(
                            index=False,
                            name=None
                        ):

                            copy.write_row(
                                tuple(
                                    python_value(value)
                                    for value in row
                                )
                            )

                    total_rows += len(frame)

                    total_defaults += int(
                        frame["default_flag"].eq(1).sum()
                    )

                    total_resolved += int(
                        frame["is_resolved"].sum()
                    )

                    logger.info(
                        "Loaded %s records",
                        f"{total_rows:,}"
                    )

            cursor.execute("""
                SELECT
                    COUNT(*),
                    COUNT(*) FILTER (
                        WHERE default_flag = 1
                    ),
                    COUNT(*) FILTER (
                        WHERE is_resolved
                    )
                FROM staging.loans
            """)

            actual = cursor.fetchone()

            expected = (
                total_rows,
                total_defaults,
                total_resolved
            )

            if actual != expected:
                raise ValueError(
                    f"Reconciliation failed: {actual} != {expected}"
                )

        connection.commit()

        print("\nSTAGING LOAD COMPLETED")
        print("=" * 50)
        print("Mode:", mode)
        print("Total records:", f"{total_rows:,}")
        print("Resolved loans:", f"{total_resolved:,}")
        print("Charged-off loans:", f"{total_defaults:,}")

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()
        engine.dispose()


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mode",
        choices=["sample", "full"],
        default="sample"
    )

    args = parser.parse_args()

    load(args.mode)
