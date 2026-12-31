import pandas as pd
import pytest

from src.preprocessing.leakage import (
    load_policy,
    get_features,
    build_model_dataset,
    create_manifest
)


def test_application_features():
    assert len(
        get_features(load_policy(), "application")
    ) == 25


def test_post_pricing_features():
    assert len(
        get_features(load_policy(), "post_pricing")
    ) == 31


def test_no_target_leakage():
    assert "default_flag" not in get_features(load_policy())


def test_no_repayment_leakage():
    assert "total_pymnt" not in get_features(load_policy())


def test_application_excludes_pricing():
    features = get_features(load_policy())

    assert "grade" not in features
    assert "int_rate" not in features
    assert "installment" not in features


def test_post_pricing_includes_grade():
    assert "grade" in get_features(
        load_policy(), "post_pricing"
    )


def test_prohibited_feature_blocked():
    policy = load_policy()

    policy["application_model"]["numeric"].append(
        "total_pymnt"
    )

    with pytest.raises(ValueError):
        get_features(policy)


def test_unknown_model():
    with pytest.raises(ValueError):
        get_features(load_policy(), "unknown")


def test_model_dataset():

    policy = load_policy()

    features = get_features(policy)

    df = pd.DataFrame({
        column: [1, 2, 3]
        for column in features
    })

    df["id"] = ["1", "2", "3"]
    df["issue_d"] = pd.Timestamp("2015-01-01")
    df["default_flag"] = pd.array(
        [0, 1, None], dtype="Int8"
    )
    df["model_eligible"] = [True, True, False]
    df["total_pymnt"] = [500, 200, 300]

    result = build_model_dataset(
        df, policy, "application"
    )

    assert len(result) == 2
    assert "total_pymnt" not in result.columns
    assert "model_eligible" not in result.columns
    assert result.shape[1] == 28


def test_manifest():
    df = pd.DataFrame({
        "loan_amnt": [1000],
        "total_pymnt": [500],
        "default_flag": [0]
    })

    manifest = create_manifest(df, load_policy())

    classification = manifest.set_index(
        "column"
    )["classification"]

    assert classification["loan_amnt"] == "Application feature"
    assert classification["total_pymnt"] == "Prohibited leakage"
    assert classification["default_flag"] == "Target only"
