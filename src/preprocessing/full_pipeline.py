"""
CreditIQ — Full Dataset Processing Pipeline
"""

import json
import logging
import shutil
import sqlite3
from pathlib import Path

import pandas as pd

from src.preprocessing.cleaning import (
    load_config,
    clean_data
)

from src.preprocessing.target import create_target

from src.preprocessing.features import engineer_features

from src.preprocessing.leakage import (
    load_policy,
    build_model_dataset
)


ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "outputs"

FINAL_DIR = ROOT / "data" / "processed" / "full"
STAGING_DIR = ROOT / "data" / "processed" / "full_staging"

CHUNK_SIZE = 50000

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def find_dataset():

    files = list(
        (ROOT / "data").rglob(
            "accepted_2007_to_2018Q4.csv.gz"
        )
    )

    if len(files) != 1:
        raise RuntimeError(
            f"Expected one source dataset, found {len(files)}"
        )

    return files[0]


def main():

    if FINAL_DIR.exists():
        raise FileExistsError(
            "Full output already exists. "
            "Archive it before rerunning."
        )

    if STAGING_DIR.exists():
        raise FileExistsError(
            "Staging output exists from an earlier run. "
            "Inspect it before deleting or restarting."
        )

    config = load_config()
    policy = load_policy()

    source = find_dataset()

    STAGING_DIR.mkdir(parents=True)

    for name in [
        "portfolio",
        "application",
        "post_pricing"
    ]:
        (STAGING_DIR / name).mkdir()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    stats = {
        "batches": 0,
        "input_rows": 0,
        "output_rows": 0,
        "resolved_loans": 0,
        "unresolved_loans": 0,
        "charged_off": 0,
        "fully_paid": 0,
        "dti_anomalies": 0,
        "income_anomalies": 0,
        "duplicate_ids": 0
    }

    db_path = STAGING_DIR / "id_registry.sqlite"

    with sqlite3.connect(db_path) as conn:

        conn.execute(
            "CREATE TABLE loan_ids "
            "(id TEXT PRIMARY KEY)"
        )

        reader = pd.read_csv(
            source,
            chunksize=CHUNK_SIZE,
            low_memory=False,
            dtype={"id": "string"}
        )

        for batch_number, raw in enumerate(reader, 1):

            logger.info(
                "Processing batch %s | rows=%s",
                batch_number, len(raw)
            )

            stats["input_rows"] += len(raw)

            cleaned, audit = clean_data(raw, config)

            try:
                with conn:
                    conn.executemany(
                        "INSERT INTO loan_ids VALUES (?)",
                        ((str(x),) for x in cleaned["id"])
                    )

            except sqlite3.IntegrityError as exc:

                raise ValueError(
                    "Duplicate loan ID detected "
                    "across processing batches"
                ) from exc

            labeled = create_target(cleaned, config)

            featured = engineer_features(labeled)

            application = build_model_dataset(
                featured, policy, "application"
            )

            post_pricing = build_model_dataset(
                featured, policy, "post_pricing"
            )

            filename = f"part_{batch_number:05d}.parquet"

            for name, frame in [
                ("portfolio", featured),
                ("application", application),
                ("post_pricing", post_pricing)
            ]:

                frame.to_parquet(
                    STAGING_DIR / name / filename,
                    index=False,
                    compression="snappy"
                )

            stats["batches"] += 1
            stats["output_rows"] += len(featured)

            resolved = int(
                featured["is_resolved"].sum()
            )

            stats["resolved_loans"] += resolved

            stats["unresolved_loans"] += (
                len(featured) - resolved
            )

            stats["charged_off"] += int(
                featured["default_flag"].eq(1).sum()
            )

            stats["fully_paid"] += int(
                featured["default_flag"].eq(0).sum()
            )

            stats["dti_anomalies"] += int(
                featured["dti_anomaly_flag"].sum()
            )

            stats["income_anomalies"] += int(
                featured["annual_inc_anomaly_flag"].sum()
            )

            audit["batch"] = batch_number

            audit.to_csv(
                STAGING_DIR / "batch_cleaning_audit.csv",
                mode="a",
                header=batch_number == 1,
                index=False
            )

            logger.info(
                "Cumulative records processed: %s",
                f'{stats["output_rows"]:,}'
            )

            del raw, cleaned, labeled
            del featured, application, post_pricing

    if stats["input_rows"] != stats["output_rows"]:
        raise ValueError("Input-output reconciliation failed")

    if (
        stats["charged_off"] + stats["fully_paid"]
        != stats["resolved_loans"]
    ):
        raise ValueError("Target reconciliation failed")

    stats["charge_off_rate_pct"] = round(
        stats["charged_off"]
        / stats["resolved_loans"] * 100,
        4
    ) if stats["resolved_loans"] else None

    stats["status"] = "COMPLETED"

    with (
        STAGING_DIR / "processing_summary.json"
    ).open("w", encoding="utf-8") as file:
        json.dump(stats, file, indent=4)

    STAGING_DIR.rename(FINAL_DIR)

    shutil.copy2(
        FINAL_DIR / "processing_summary.json",
        OUTPUT_DIR / "full_processing_summary.json"
    )

    print("\nFULL DATASET PROCESSING REPORT")
    print("=" * 70)

    for key, value in stats.items():
        print(f"{key:30}: {value}")


if __name__ == "__main__":
    main()
