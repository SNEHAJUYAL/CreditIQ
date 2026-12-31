"""
CreditIQ — Permutation Feature Importance
"""

from pathlib import Path
import json

import joblib
import pandas as pd

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt

from sklearn.inspection import permutation_importance

from src.preprocessing.leakage import load_policy
from src.models.train_baselines import prepare_features


ROOT = Path(__file__).resolve().parents[2]

MODELS = ROOT / "models"
OUTPUT = ROOT / "outputs" / "models"
FIGURES = ROOT / "outputs" / "figures"

FIGURES.mkdir(parents=True, exist_ok=True)


def main():

    df = pd.read_parquet(
        ROOT / "data" / "modeling" / "validation.parquet"
    )

    sample = df.sample(
        n=min(10000, len(df)),
        random_state=42
    )

    features = json.loads(
        (OUTPUT / "model_features.json").read_text()
    )

    categorical = (
        load_policy()["application_model"]["categorical"]
    )

    X = prepare_features(
        sample, features, categorical
    )

    y = sample["default_flag"].astype(int)

    results = []

    for name in [
        "logistic_regression",
        "random_forest",
        "gradient_boosting"
    ]:

        print(f"\nCalculating importance: {name}")

        model = joblib.load(
            MODELS / f"{name}.joblib"
        )

        estimator = model.named_steps["model"]

        if hasattr(estimator, "n_jobs"):
            estimator.set_params(n_jobs=1)

        importance = permutation_importance(
            model,
            X,
            y,
            scoring="roc_auc",
            n_repeats=5,
            random_state=42,
            n_jobs=2
        )

        result = pd.DataFrame({
            "model": name,
            "feature": features,
            "importance": importance.importances_mean,
            "importance_std": importance.importances_std
        })

        result = result.sort_values(
            "importance",
            ascending=False
        )

        results.append(result)

        result.to_csv(
            OUTPUT / f"{name}_importance.csv",
            index=False
        )

        top = result.head(15).sort_values(
            "importance"
        )

        plt.figure(figsize=(10, 7))

        plt.barh(
            top["feature"],
            top["importance"],
            xerr=top["importance_std"],
            color="#154C79",
            alpha=0.9,
            capsize=3
        )

        plt.title(
            f"CreditIQ | {name.replace('_', ' ').title()}",
            fontsize=15,
            fontweight="bold"
        )

        plt.xlabel("Mean decrease in validation ROC-AUC")

        plt.tight_layout()

        plt.savefig(
            FIGURES / f"importance_{name}.png",
            dpi=300,
            bbox_inches="tight"
        )

        plt.close()

        print(result.head(10).to_string(index=False))

    combined = pd.concat(
        results,
        ignore_index=True
    )

    combined.to_csv(
        OUTPUT / "all_feature_importance.csv",
        index=False
    )

    print("\nFeature importance completed.")


if __name__ == "__main__":
    main()
