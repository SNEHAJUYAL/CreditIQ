"""
CreditIQ — Retrospective Modelling Dataset
"""

from pathlib import Path
import json

import pandas as pd
import yaml

from src.preprocessing.leakage import (
    load_policy,
    get_features
)


ROOT = Path(__file__).resolve().parents[2]

OUTPUT = ROOT / "data" / "modeling"

REPORTS = ROOT / "outputs" / "models"


def load_config():

    with (
        ROOT / "config" / "model_config.yaml"
    ).open(encoding="utf-8") as file:

        return yaml.safe_load(file)


def main():

    config = load_config()

    policy = load_policy()

    features = get_features(
        policy,
        config["dataset"]["model_type"]
    )

    # Term is constant in the selected population.
    features = [
        col for col in features
        if col != "term_months"
    ]

    columns = list(dict.fromkeys(
        features + [
            "id",
            "issue_d",
            "term_months",
            "default_flag",
            "model_eligible",
            "loan_status"
        ]
    ))

    source = ROOT / config["dataset"]["source"]

    files = sorted(source.glob("*.parquet"))

    if len(files) != 46:
        raise ValueError("Expected 46 portfolio files")

    split = config["temporal_split"]

    start = pd.Timestamp(split["train_start"])
    train_end = pd.Timestamp(split["train_end"])
    val_end = pd.Timestamp(split["validation_end"])
    test_end = pd.Timestamp(split["test_end"])

    if not start < train_end < val_end < test_end:
        raise ValueError("Invalid split boundaries")

    frames = []

    for file in files:

        batch = pd.read_parquet(
            file,
            columns=columns
        )

        dates = pd.to_datetime(batch["issue_d"])

        mask = (
            dates.ge(start)
            & dates.lt(test_end)
            & batch["term_months"].eq(
                config["dataset"]["term_months"]
            )
        )

        frames.append(batch.loc[mask].copy())

    population = pd.concat(
        frames,
        ignore_index=True
    )

    if population.empty:
        raise ValueError("No eligible loan cohorts")

    population["issue_year"] = (
        population["issue_d"].dt.year
    )

    coverage = population.groupby(
        "issue_year"
    ).agg(
        total_loans=("id", "count"),
        resolved_loans=("default_flag", "count"),
        charged_off=("default_flag", "sum")
    )

    coverage["resolution_rate"] = (
        coverage["resolved_loans"]
        / coverage["total_loans"]
    )

    REPORTS.mkdir(parents=True, exist_ok=True)

    coverage.to_csv(
        REPORTS / "selected_cohort_coverage.csv"
    )

    print("\nSELECTED COHORT COVERAGE")
    print(coverage.to_string())

    minimum = config["dataset"][
        "minimum_resolution_rate"
    ]

    if (coverage["resolution_rate"] < minimum).any():

        raise ValueError(
            "A selected cohort has insufficient "
            "resolution coverage. Review the cohort report."
        )

    eligible = population.loc[
        population["model_eligible"].eq(True)
        & population["default_flag"].notna()
    ].copy()

    if eligible["id"].duplicated().any():
        raise ValueError("Duplicate loan IDs")

    eligible["default_flag"] = (
        eligible["default_flag"].astype(int)
    )

    if not eligible["default_flag"].isin([0, 1]).all():
        raise ValueError("Invalid target labels")

    dates = eligible["issue_d"]

    datasets = {
        "train": eligible.loc[
            dates.lt(train_end)
        ],

        "validation": eligible.loc[
            dates.ge(train_end)
            & dates.lt(val_end)
        ],

        "test": eligible.loc[
            dates.ge(val_end)
            & dates.lt(test_end)
        ]
    }

    OUTPUT.mkdir(parents=True, exist_ok=True)

    report = {}

    keep = ["id", "issue_d"] + features + [
        "default_flag"
    ]

    for name, frame in datasets.items():

        if frame.empty:
            raise ValueError(f"Empty {name} dataset")

        if frame["default_flag"].nunique() != 2:
            raise ValueError(
                f"Only one target class in {name}"
            )

        frame = frame[keep].sort_values(
            ["issue_d", "id"]
        )

        frame.to_parquet(
            OUTPUT / f"{name}.parquet",
            index=False,
            compression="zstd"
        )

        report[name] = {
            "records": len(frame),
            "start_date": str(
                frame["issue_d"].min().date()
            ),
            "end_date": str(
                frame["issue_d"].max().date()
            ),
            "features": len(features)
        }

        print(f"\n{name.upper()} DATASET")
        print("Records:", f"{len(frame):,}")
        print("Features:", len(features))

    if sum(
        len(frame) for frame in datasets.values()
    ) != len(eligible):

        raise ValueError("Split reconciliation failed")

    with (
        REPORTS / "dataset_summary.json"
    ).open("w", encoding="utf-8") as file:

        json.dump(report, file, indent=4)

    with (
        REPORTS / "model_features.json"
    ).open("w", encoding="utf-8") as file:

        json.dump(features, file, indent=4)

    print("\nMODELLING DATASETS CREATED SUCCESSFULLY")


if __name__ == "__main__":
    main()
