import numpy as np
import pytest

from src.models.stability import (
    calculate_psi,
    classify_psi
)


def test_identical_distribution():

    x = np.arange(100)

    assert calculate_psi(
        x, x
    ) == pytest.approx(0)


def test_different_distribution():

    x = np.arange(100)

    y = np.arange(100, 200)

    assert calculate_psi(x, y) > 0


def test_constant_distribution():

    x = np.ones(100)

    assert calculate_psi(
        x, x
    ) == pytest.approx(0)


def test_constant_distribution_shift():

    x = np.ones(100)

    y = np.ones(100) * 2

    assert calculate_psi(x, y) > 0


def test_missing_values():

    x = [1, 2, 3, np.nan]

    result = calculate_psi(x, x)

    assert result == pytest.approx(0)


def test_low_shift():

    assert classify_psi(0.05) == "Low shift"


def test_moderate_shift():

    assert classify_psi(0.15) == "Moderate shift"


def test_substantial_shift():

    assert classify_psi(0.40) == "Substantial shift"


def test_empty_population():

    with pytest.raises(ValueError):
        calculate_psi([], [1, 2, 3])


def test_missing_reference():

    with pytest.raises(ValueError):
        calculate_psi(
            [np.nan, np.nan],
            [1, 2]
        )
