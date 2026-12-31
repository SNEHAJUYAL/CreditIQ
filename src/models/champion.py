"""
CreditIQ — Selected Calibrated Charge-Off Model
"""

import json
from pathlib import Path

import joblib
import numpy as np

from src.models.train_baselines import prepare_features
from src.models.calibration import logit_transform
from src.preprocessing.leakage import load_policy, get_features


ROOT = Path(__file__).resolve().parents[2]

MODELS = ROOT / "models"
REPORTS = ROOT / "outputs" / "models"


class CreditIQModel:

    def __init__(self):

        self.model = joblib.load(
            MODELS / "gradient_boosting.joblib"
        )

        self.calibrator = joblib.load(
            MODELS / "gradient_boosting_sigmoid.joblib"
        )

        self.features = json.loads(
            (
                REPORTS / "model_features.json"
            ).read_text()
        )

        policy = load_policy()

        self.categorical = [
            column
            for column in
            policy["application_model"]["categorical"]
            if column in self.features
        ]

        approved = [
            column
            for column in get_features(policy, "application")
            if column != "term_months"
        ]

        if self.features != approved:
            raise ValueError(
                "Feature manifest differs from approved policy"
            )

        if list(self.model.feature_names_in_) != self.features:
            raise ValueError(
                "Trained model feature mismatch"
            )

    def predict(self, df):

        missing = set(self.features) - set(df.columns)

        if missing:
            raise ValueError(
                f"Missing features: {sorted(missing)}"
            )

        if "term_months" in df.columns:

            if not df["term_months"].eq(36).fillna(False).all():
                raise ValueError(
                    "Model supports 36-month loans only"
                )

        X = prepare_features(
            df,
            self.features,
            self.categorical
        )

        raw = self.model.predict_proba(X)[:, 1]

        calibrated = self.calibrator.predict_proba(
            logit_transform(raw)
        )[:, 1]

        if not np.isfinite(calibrated).all():
            raise ValueError("Non-finite predictions")

        if (
            (calibrated < 0).any()
            or (calibrated > 1).any()
        ):
            raise ValueError("Invalid probabilities")

        return raw, calibrated
