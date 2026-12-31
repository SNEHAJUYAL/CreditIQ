import numpy as np
import pandas as pd
import pytest

from src.preprocessing.cleaning import (
    load_config,
    clean_data,
    generate_report
)


@pytest.fixture
def config():
    return load_config()


@pytest.fixture
def sample():
    return pd.DataFrame({
        "id": ["1", "2", "3", "4", "5"],
        "loan_amnt": [10000, 5000, 15000, 8000, 12000],
        "annual_inc": [50000, 30000, 75000, 1770, 60000],
        "dti": [15.5, 20.0, 30.0, 999.0, 0.0],
        "term": ["36 months", "60 months", "36 months",
                 "36 months", "60 months"],
        "issue_d": ["Jan-2015"] * 5,
        "earliest_cr_line": ["Jan-2000"] * 5,
        "loan_status": [
            "Fully Paid",
            "Charged Off",
            "Current",
            "Fully Paid",
            "Late (31-120 days)"
        ]
    })


def test_load_cleaning_config(config):
    assert config["dataset"] == "accepted_loans"


def test_preserve_row_count(sample, config):
    cleaned, _ = clean_data(sample, config)
    assert len(cleaned) == len(sample)


def test_raw_data_unchanged(sample, config):
    original = sample.copy(deep=True)
    clean_data(sample, config)
    pd.testing.assert_frame_equal(sample, original)


def test_dti_anomaly(sample, config):
    cleaned, _ = clean_data(sample, config)
    assert pd.isna(cleaned.loc[3, "dti"])
    assert cleaned.loc[3, "dti_raw"] == 999
    assert cleaned.loc[3, "dti_anomaly_flag"] == 1


def test_valid_dti_preserved(sample, config):
    cleaned, _ = clean_data(sample, config)
    assert cleaned.loc[0, "dti"] == 15.5
    assert cleaned.loc[0, "dti_anomaly_flag"] == 0


def test_zero_dti_valid(sample, config):
    cleaned, _ = clean_data(sample, config)
    assert cleaned.loc[4, "dti"] == 0


def test_negative_dti(sample, config):
    sample.loc[0, "dti"] = -10
    cleaned, _ = clean_data(sample, config)
    assert pd.isna(cleaned.loc[0, "dti"])


def test_term_conversion(sample, config):
    cleaned, _ = clean_data(sample, config)
    assert cleaned["term_months"].tolist() == [
        36, 60, 36, 36, 60
    ]


def test_invalid_term(sample, config):
    sample.loc[0, "term"] = "48 months"

    with pytest.raises(ValueError):
        clean_data(sample, config)


def test_date_conversion(sample, config):
    cleaned, _ = clean_data(sample, config)

    assert pd.api.types.is_datetime64_any_dtype(
        cleaned["issue_d"]
    )


def test_invalid_date(sample, config):
    sample.loc[0, "issue_d"] = "invalid"
    cleaned, _ = clean_data(sample, config)

    assert pd.isna(cleaned.loc[0, "issue_d"])
    assert cleaned.loc[0, "issue_d_missing_flag"] == 1


def test_duplicate_ids(sample, config):
    sample.loc[1, "id"] = "1"

    with pytest.raises(ValueError):
        clean_data(sample, config)


def test_missing_id(sample, config):
    sample.loc[0, "id"] = None

    with pytest.raises(ValueError):
        clean_data(sample, config)


def test_invalid_loan_amount(sample, config):
    sample.loc[0, "loan_amnt"] = -100

    with pytest.raises(ValueError):
        clean_data(sample, config)


def test_income_anomaly(sample, config):
    sample.loc[0, "annual_inc"] = 0
    cleaned, _ = clean_data(sample, config)

    assert cleaned.loc[0, "annual_inc_anomaly_flag"] == 1


def test_missing_required_column(sample, config):
    sample = sample.drop(columns=["dti"])

    with pytest.raises(ValueError):
        clean_data(sample, config)


def test_empty_dataset(sample, config):
    with pytest.raises(ValueError):
        clean_data(sample.iloc[:0], config)


def test_missing_loan_status(sample, config):
    sample.loc[0, "loan_status"] = None

    with pytest.raises(ValueError):
        clean_data(sample, config)


def test_audit_generation(sample, config):
    _, audit = clean_data(sample, config)

    assert not audit.empty
    assert "affected_rows" in audit.columns


def test_cleaning_report(sample, config):
    cleaned, audit = clean_data(sample, config)
    report = generate_report(sample, cleaned, audit)

    assert report["input_rows"] == 5
    assert report["output_rows"] == 5
    assert report["rows_removed"] == 0
    assert report["dti_anomalies"] == 1
    assert report["duplicate_ids"] == 0
    assert report["status"] == "COMPLETED"
