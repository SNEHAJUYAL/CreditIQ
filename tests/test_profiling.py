import pandas as pd

from src.ingestion.profiling import profile_dataframe


def test_column_count():

    df = pd.DataFrame({
        "loan_amount": [1000, 2000],
        "interest_rate": [10, 12]
    })

    result = profile_dataframe(df)

    assert result["column_count"] == 2


def test_missing_values():

    df = pd.DataFrame({
        "income": [50000, None, 60000, None]
    })

    result = profile_dataframe(df)

    assert result["columns"][0]["missing_count"] == 2

    assert (
        result["columns"][0]["missing_percentage"]
        == 50.0
    )


def test_duplicate_rows():

    df = pd.DataFrame({
        "loan_amount": [1000, 1000, 2000]
    })

    result = profile_dataframe(df)

    assert result["duplicate_sample_rows"] == 1


def test_unique_values():

    df = pd.DataFrame({
        "grade": ["A", "A", "B", None]
    })

    result = profile_dataframe(df)

    assert (
        result["columns"][0]["unique_non_null_values"]
        == 2
    )


def test_empty_dataframe():

    df = pd.DataFrame(columns=["loan_amount"])

    result = profile_dataframe(df)

    assert result["sample_rows"] == 0

    assert (
        result["columns"][0]["missing_percentage"]
        == 0.0
    )