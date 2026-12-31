import numpy as np
import pandas as pd
import pytest

from src.models.final_evaluation import create_deciles
from src.models.calibration import logit_transform


@pytest.fixture
def sample():

    return pd.DataFrame({
        "id": [str(i) for i in range(100)],
        "charge_off_probability": np.linspace(
            0.01, 0.99, 100
        ),
        "default_flag": [0] * 80 + [1] * 20
    })


def test_decile_count(sample):

    _, deciles = create_deciles(sample)

    assert len(deciles) == 10


def test_decile_population(sample):

    _, deciles = create_deciles(sample)

    assert deciles["loans"].sum() == 100


def test_decile_charge_offs(sample):

    _, deciles = create_deciles(sample)

    assert deciles["charged_off"].sum() == 20


def test_final_capture(sample):

    _, deciles = create_deciles(sample)

    assert deciles.iloc[-1][
        "cumulative_capture_pct"
    ] == pytest.approx(100)


def test_final_population(sample):

    _, deciles = create_deciles(sample)

    assert deciles.iloc[-1][
        "cumulative_population_pct"
    ] == pytest.approx(100)


def test_highest_risk_first(sample):

    scored, _ = create_deciles(sample)

    assert scored[
        "charge_off_probability"
    ].is_monotonic_decreasing


def test_top_decile_lift(sample):

    _, deciles = create_deciles(sample)

    assert deciles.iloc[0]["lift"] == pytest.approx(5)


def test_logit_finite():

    result = logit_transform(
        np.array([0, 0.5, 1])
    )

    assert np.isfinite(result).all()


def test_logit_midpoint():

    result = logit_transform(
        np.array([0.5])
    )

    assert result[0, 0] == pytest.approx(0)


def test_decile_preserves_input(sample):

    original = sample.copy(deep=True)

    create_deciles(sample)

    pd.testing.assert_frame_equal(sample, original)
