"""
CreditIQ — Feature Eligibility and Leakage Prevention
"""

from pathlib import Path

import pandas as pd
import yaml


ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_DIR = ROOT / "outputs"


def load_policy():

    with (
        ROOT / "config" / "feature_policy.yaml"
    ).open(encoding="utf-8") as file:
        return yaml.safe_load(file)


def get_features(policy, model="application"):

    if model not in {"application", "post_pricing"}:
        raise ValueError(f"Unknown model: {model}")

    numeric = list(
        policy["application_model"]["numeric"]
    )

    categorical = list(
        policy["application_model"]["categorical"]
    )

    if model == "post_pricing":

        numeric += policy[
            "post_pricing_model"
        ]["additional_numeric"]

        categorical += policy[
            "post_pricing_model"
        ]["additional_categorical"]

    features = numeric + categorical

    forbidden = (
        set(policy["prohibited_features"])
        | set(policy["excluded_identifiers"])
    )

    overlap = set(features) & forbidden

    if overlap:
        raise ValueError(
            f"Prohibited features detected: {overlap}"
        )

    if len(features) != len(set(features)):
        raise ValueError("Duplicate features detected")

    return features


def build_model_dataset(df, policy, model):

    features = get_features(policy, model)

    metadata = policy["metadata"]

    target = policy["target"]

    required = metadata + features + [
        target, "model_eligible"
    ]

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing required fields: {sorted(missing)}"
        )

    eligible = df["model_eligible"].eq(True).fillna(False)

    result = df.loc[
        eligible,
        metadata + features + [target]
    ].copy()

    if result[target].isna().any():
        raise ValueError("Missing target labels")

    if not result[target].isin([0, 1]).all():
        raise ValueError("Invalid target labels")

    return result


def create_manifest(df, policy):

    application = set(
        get_features(policy, "application")
    )

    post_pricing = set(
        get_features(policy, "post_pricing")
    )

    prohibited = set(
        policy["prohibited_features"]
    )

    records = []

    for column in df.columns:

        if column == policy["target"]:
            classification = "Target only"

        elif column in application:
            classification = "Application feature"

        elif column in post_pricing:
            classification = "Post-pricing feature"

        elif column in policy["metadata"]:
            classification = "Metadata only"

        elif column in prohibited:
            classification = "Prohibited leakage"

        else:
            classification = "Excluded by policy"

        records.append({
            "column": column,
            "classification": classification,
            "application_model": column in application,
            "post_pricing_model": column in post_pricing,
            "dtype": str(df[column].dtype),
            "missing_percent": round(
                df[column].isna().mean() * 100, 4
            )
        })

    return pd.DataFrame(records)


def main():

    policy = load_policy()

    df = pd.read_parquet(
        PROCESSED_DIR / "accepted_loans_features.parquet"
    )

    manifest = create_manifest(df, policy)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    manifest.to_csv(
        OUTPUT_DIR / "feature_manifest.csv",
        index=False
    )

    for model in ["application", "post_pricing"]:

        dataset = build_model_dataset(
            df, policy, model
        )

        dataset.to_parquet(
            PROCESSED_DIR / f"{model}_model_dataset.parquet",
            index=False,
            compression="snappy"
        )

        print(f"\nMODEL: {model.upper()}")
        print(f"Records: {len(dataset):,}")
        print(f"Features: {len(get_features(policy, model))}")
        print(f"Total columns: {dataset.shape[1]}")
        print(
            "Charge-off rate:",
            round(dataset["default_flag"].mean() * 100, 2)
        )

    print("\nFEATURE CLASSIFICATION")
    print(manifest["classification"].value_counts())

    print("\nLeakage prevention completed")


if __name__ == "__main__":
    main()
