import pandas as pd
import pytest

from src.preprocessing.split import temporal_split


@pytest.fixture
def sample():

    return pd.DataFrame({
        "id": list("ABCDEFGH"),
        "issue_d": pd.to_datetime([
            "2012-01-01", "2012-06-01",
            "2013-01-01", "2013-06-01",
            "2014-01-01", "2014-06-01",
            "2015-01-01", "2015-06-01"
        ]),
        "default_flag": [0, 1, 0, 1, 0, 1, 0, 1]
    })


def split_sample(sample):

    return temporal_split(
        sample,
        "2013-01-01",
        "2014-01-01",
        "2015-01-01"
    )


def test_split_sizes(sample):

    train, val, test, excluded = split_sample(sample)

    assert len(train) == 2
    assert len(val) == 2
    assert len(test) == 2
    assert len(excluded) == 2


def test_no_temporal_overlap(sample):

    train, val, test, _ = split_sample(sample)

    assert train.issue_d.max() < val.issue_d.min()
    assert val.issue_d.max() < test.issue_d.min()


def test_no_id_overlap(sample):

    train, val, test, _ = split_sample(sample)

    assert set(train.id).isdisjoint(val.id)
    assert set(train.id).isdisjoint(test.id)
    assert set(val.id).isdisjoint(test.id)


def test_row_reconciliation(sample):

    parts = split_sample(sample)

    assert sum(len(x) for x in parts) == len(sample)


def test_invalid_boundaries(sample):

    with pytest.raises(ValueError):

        temporal_split(
            sample,
            "2014-01-01",
            "2013-01-01",
            "2015-01-01"
        )


def test_empty_split(sample):

    with pytest.raises(ValueError):

        temporal_split(
            sample,
            "2010-01-01",
            "2014-01-01",
            "2015-01-01"
        )


def test_missing_date(sample):

    sample.loc[0, "issue_d"] = pd.NaT

    with pytest.raises(ValueError):
        split_sample(sample)


def test_single_target_class(sample):

    sample["default_flag"] = 0

    with pytest.raises(ValueError):
        split_sample(sample)
