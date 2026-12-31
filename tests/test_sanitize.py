import pandas as pd
import pytest

from src.preprocessing.sanitize import sanitize_batch


@pytest.fixture
def sample():

    return pd.DataFrame({
        "id": [
            "12345",
            "67890",
            "Total amount funded in policy code 1: 500000",
            "Loans that do not meet the credit policy"
        ],
        "loan_status": [
            "Fully Paid",
            "Charged Off",
            None,
            None
        ],
        "issue_d": [
            "Jan-2015",
            "Feb-2015",
            None,
            None
        ],
        "term": [
            "36 months",
            "60 months",
            None,
            None
        ]
    })


def test_valid_loans(sample):
    cleaned, _ = sanitize_batch(sample)
    assert len(cleaned) == 2


def test_excluded_records(sample):
    _, excluded = sanitize_batch(sample)
    assert len(excluded) == 2


def test_funding_summary(sample):
    _, excluded = sanitize_batch(sample)
    assert "Funding summary" in (
        excluded["exclusion_reason"].values
    )


def test_policy_heading(sample):
    _, excluded = sanitize_batch(sample)
    assert "Credit policy section heading" in (
        excluded["exclusion_reason"].values
    )


def test_unknown_record(sample):
    sample.loc[0, "id"] = "INVALID"

    with pytest.raises(ValueError):
        sanitize_batch(sample)


def test_preserve_original(sample):
    original = sample.copy(deep=True)
    sanitize_batch(sample)
    pd.testing.assert_frame_equal(sample, original)


def test_reconciliation(sample):
    cleaned, excluded = sanitize_batch(sample)

    assert len(cleaned) + len(excluded) == len(sample)


def test_historical_loan_preserved(sample):

    sample.loc[0, "loan_status"] = (
        "Does not meet the credit policy. Status:Fully Paid"
    )

    cleaned, _ = sanitize_batch(sample)

    assert "12345" in cleaned["id"].values


def test_missing_id(sample):

    sample.loc[0, "id"] = None

    with pytest.raises(ValueError):
        sanitize_batch(sample)


def test_heading_with_loan_data_rejected(sample):

    sample.loc[3, "loan_status"] = "Current"

    with pytest.raises(ValueError):
        sanitize_batch(sample)
