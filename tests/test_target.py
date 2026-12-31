import pandas as pd
import pytest

from src.preprocessing.target import (
    load_config,
    create_target,
    generate_target_summary
)


@pytest.fixture
def config():
    return load_config()


@pytest.fixture
def sample():
    return pd.DataFrame({
        "id": ["1", "2", "3", "4", "5", "6"],
        "loan_status": [
            "Fully Paid",
            "Charged Off",
            "Current",
            "Late (31-120 days)",
            "In Grace Period",
            "Fully Paid"
        ]
    })


def test_fully_paid_target(sample, config):
    result = create_target(sample, config)
    assert result.loc[0, "default_flag"] == 0


def test_charged_off_target(sample, config):
    result = create_target(sample, config)
    assert result.loc[1, "default_flag"] == 1


def test_current_unresolved(sample, config):
    result = create_target(sample, config)
    assert pd.isna(result.loc[2, "default_flag"])


def test_late_unresolved(sample, config):
    result = create_target(sample, config)
    assert pd.isna(result.loc[3, "default_flag"])


def test_grace_period_unresolved(sample, config):
    result = create_target(sample, config)
    assert pd.isna(result.loc[4, "default_flag"])


def test_resolved_count(sample, config):
    result = create_target(sample, config)
    assert result["is_resolved"].sum() == 3


def test_model_eligibility(sample, config):
    result = create_target(sample, config)
    assert result["model_eligible"].sum() == 3


def test_preserve_all_records(sample, config):
    result = create_target(sample, config)
    assert len(result) == len(sample)


def test_target_dtype(sample, config):
    result = create_target(sample, config)
    assert str(result["default_flag"].dtype) == "Int8"


def test_original_unchanged(sample, config):
    original = sample.copy(deep=True)
    create_target(sample, config)
    pd.testing.assert_frame_equal(sample, original)


def test_missing_source_column(sample, config):
    with pytest.raises(ValueError):
        create_target(sample.drop(columns=["loan_status"]), config)


def test_empty_dataset(sample, config):
    with pytest.raises(ValueError):
        create_target(sample.iloc[:0], config)


def test_missing_status(sample, config):
    sample.loc[0, "loan_status"] = None

    with pytest.raises(ValueError):
        create_target(sample, config)


def test_unknown_status(sample, config):
    sample.loc[0, "loan_status"] = "Unknown"
    result = create_target(sample, config)

    assert pd.isna(result.loc[0, "default_flag"])
    assert not result.loc[0, "model_eligible"]


def test_target_summary(sample, config):
    result = create_target(sample, config)
    summary = generate_target_summary(result)

    assert summary["total_loans"] == 6
    assert summary["resolved_loans"] == 3
    assert summary["default_loans"] == 1
    assert summary["non_default_loans"] == 2
    assert summary["unresolved_loans"] == 3
    assert summary["charge_off_rate_percent"] == 33.3333


def test_no_resolved_loans(config):
    sample = pd.DataFrame({
        "loan_status": ["Current", "In Grace Period"]
    })

    result = create_target(sample, config)
    summary = generate_target_summary(result)

    assert summary["resolved_loans"] == 0
    assert summary["charge_off_rate_percent"] is None
