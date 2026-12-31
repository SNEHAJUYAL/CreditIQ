import numpy as np
import pandas as pd
import pytest

from src.preprocessing.features import (
    safe_divide,
    engineer_features,
    generate_feature_report
)


@pytest.fixture
def sample():
    return pd.DataFrame({
        "loan_amnt": [10000, 5000],
        "annual_inc": [50000, 0],
        "installment": [300, 150],
        "fico_range_low": [700, 660],
        "fico_range_high": [704, 664],
        "issue_d": ["2015-01-01", "2015-01-01"],
        "earliest_cr_line": [
            "2000-01-01", "2010-01-01"
        ],
        "dti": [20, np.nan],
        "revol_util": ["45%", "60%"],
        "delinq_2yrs": [0, 2],
        "inq_last_6mths": [1, 4]
    })


def test_fico_midpoint(sample):
    result = engineer_features(sample)
    assert result.loc[0, "fico_midpoint"] == 702


def test_credit_history(sample):
    result = engineer_features(sample)
    assert result.loc[0, "credit_history_years"] == 15


def test_loan_to_income(sample):
    result = engineer_features(sample)
    assert result.loc[0, "loan_to_income"] == 20


def test_installment_to_income(sample):
    result = engineer_features(sample)
    assert result.loc[0, "installment_to_income"] == pytest.approx(7.2)


def test_annual_payment_burden(sample):
    result = engineer_features(sample)
    assert result.loc[0, "annual_payment_burden"] == 3600


def test_zero_income(sample):
    result = engineer_features(sample)
    assert pd.isna(result.loc[1, "loan_to_income"])


def test_revolving_utilization(sample):
    result = engineer_features(sample)
    assert result.loc[0, "revolving_utilization"] == 45


def test_delinquency_flag(sample):
    result = engineer_features(sample)
    assert result["delinquency_flag"].tolist() == [0, 1]


def test_inquiry_flag(sample):
    result = engineer_features(sample)
    assert result["high_inquiry_flag"].tolist() == [0, 1]


def test_preserve_rows(sample):
    assert len(engineer_features(sample)) == len(sample)


def test_original_unchanged(sample):
    original = sample.copy(deep=True)
    engineer_features(sample)
    pd.testing.assert_frame_equal(sample, original)


def test_empty_dataset(sample):
    with pytest.raises(ValueError):
        engineer_features(sample.iloc[:0])


def test_missing_column(sample):
    with pytest.raises(ValueError):
        engineer_features(
            sample.drop(columns=["annual_inc"])
        )


def test_negative_credit_history(sample):
    sample.loc[0, "earliest_cr_line"] = "2020-01-01"
    result = engineer_features(sample)
    assert pd.isna(result.loc[0, "credit_history_years"])


def test_safe_division():
    result = safe_divide(
        pd.Series([10, 20]),
        pd.Series([2, 0])
    )

    assert result.iloc[0] == 5
    assert pd.isna(result.iloc[1])


def test_feature_report(sample):
    result = engineer_features(sample)
    report = generate_feature_report(sample, result)
    assert report["new_features"] == 13


def test_missing_delinquency(sample):
    sample.loc[0, "delinq_2yrs"] = np.nan
    result = engineer_features(sample)
    assert pd.isna(result.loc[0, "delinquency_flag"])


def test_invalid_fico(sample):
    sample.loc[0, "fico_range_low"] = 900
    result = engineer_features(sample)
    assert pd.isna(result.loc[0, "fico_midpoint"])
