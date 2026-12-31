import numpy as np
import pytest

from src.models.metrics import evaluate_probabilities


def test_perfect_auc():

    metrics = evaluate_probabilities(
        [0, 0, 1, 1],
        [0.1, 0.2, 0.8, 0.9]
    )

    assert metrics["roc_auc"] == 1.0


def test_perfect_gini():

    metrics = evaluate_probabilities(
        [0, 1],
        [0.1, 0.9]
    )

    assert metrics["gini"] == 1.0


def test_perfect_ks():

    metrics = evaluate_probabilities(
        [0, 1],
        [0.1, 0.9]
    )

    assert metrics["ks_statistic"] == 1.0


def test_constant_prediction():

    metrics = evaluate_probabilities(
        [0, 0, 1, 1],
        [0.5, 0.5, 0.5, 0.5]
    )

    assert metrics["roc_auc"] == 0.5
    assert metrics["gini"] == 0.0


def test_invalid_probability():

    with pytest.raises(ValueError):

        evaluate_probabilities(
            [0, 1],
            [0.1, 1.5]
        )


def test_negative_probability():

    with pytest.raises(ValueError):

        evaluate_probabilities(
            [0, 1],
            [-0.1, 0.9]
        )


def test_missing_probability():

    with pytest.raises(ValueError):

        evaluate_probabilities(
            [0, 1],
            [np.nan, 0.9]
        )


def test_single_class():

    with pytest.raises(ValueError):

        evaluate_probabilities(
            [0, 0],
            [0.1, 0.2]
        )


def test_brier_score():

    metrics = evaluate_probabilities(
        [0, 1],
        [0.2, 0.8]
    )

    assert metrics["brier_score"] == pytest.approx(0.04)


def test_actual_event_rate():

    metrics = evaluate_probabilities(
        [0, 0, 0, 1],
        [0.1, 0.2, 0.3, 0.9]
    )

    assert metrics["actual_charge_off_rate"] == 0.25
