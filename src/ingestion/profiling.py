import json
import logging

import pandas as pd

from pathlib import Path
from src.config import PROJECT_ROOT, load_config


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def profile_dataframe(df: pd.DataFrame) -> dict:
    """Generate column-level profiling statistics."""

    row_count = len(df)

    columns = []

    for column in df.columns:

        series = df[column]
        missing_count = int(series.isna().sum())

        columns.append({
            "column_name": str(column),
            "inferred_dtype": str(series.dtype),
            "missing_count": missing_count,
            "missing_percentage": round(
                missing_count / row_count * 100, 2
            ) if row_count else 0.0,
            "unique_non_null_values": int(
                series.nunique(dropna=True)
            )
        })

    return {
        "sample_rows": row_count,
        "column_count": len(df.columns),
        "duplicate_sample_rows": int(
            df.duplicated().sum()
        ),
        "memory_usage_bytes": int(
            df.memory_usage(deep=True).sum()
        ),
        "columns": columns
    }


def profile_file(
    file_path: Path,
    sample_size: int = 10000
) -> dict:
    """Profile a bounded sample from a CSV file."""

    logger.info("Profiling %s", file_path.name)

    df = pd.read_csv(
        file_path,
        compression="infer",
        nrows=sample_size,
        low_memory=False
    )

    result = profile_dataframe(df)

    result["file_name"] = file_path.name
    result["profiling_method"] = "first_n_rows"
    result["sample_limit"] = sample_size

    return result


def generate_profiles() -> list:

    config = load_config()

    raw_path = (
        PROJECT_ROOT / config["paths"]["raw_data"]
    )

    expected_files = [
        raw_path / "lendingclub"
        / "accepted_2007_to_2018Q4.csv.gz",

        raw_path / "lendingclub"
        / "rejected_2007_to_2018Q4.csv.gz",

        raw_path / "fred" / "UNRATE.csv",

        raw_path / "fred" / "CORCACBS.csv"
    ]

    profiles = []

    for file_path in expected_files:

        if not file_path.is_file():
            raise FileNotFoundError(file_path)

        profiles.append(profile_file(file_path))

    return profiles


def save_profiles(profiles: list) -> None:

    output_path = PROJECT_ROOT / "outputs"

    output_path.mkdir(
        parents=True,
        exist_ok=True
    )

    with (output_path / "data_profiles.json").open(
        "w", encoding="utf-8"
    ) as file:

        json.dump(profiles, file, indent=4)

    summary = []

    for profile in profiles:

        for column in profile["columns"]:

            summary.append({
                "dataset": profile["file_name"],
                **column
            })

    pd.DataFrame(summary).to_csv(
        output_path / "column_profiles.csv",
        index=False
    )


if __name__ == "__main__":

    profiles = generate_profiles()

    save_profiles(profiles)

    for profile in profiles:

        print("\nDataset:", profile["file_name"])
        print("Sample rows:", profile["sample_rows"])
        print("Columns:", profile["column_count"])
        print(
            "Duplicate sample rows:",
            profile["duplicate_sample_rows"]
        )

    print("\nProfiling completed successfully.")
    