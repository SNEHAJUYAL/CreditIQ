import pandas as pd
import pytest

from src.models.loss_severity import (
    calculate_historical_loss,
    estimate_parameters
)

from src.models.expected_loss import (
    calculate_expected_loss
)

from src.profitability.profitability import (
    calculate_profitability
)


@pytest.fixture
def loan():

    return pd.DataFrame({

        "funded_amount": [10000.0],
        "principal_received": [4000.0],
        "recoveries": [1000.0],
        "collection_recovery_fee": [100.0],
        "fico_midpoint": [700],
        "charge_off_probability": [0.20],
        "lgd_proxy": [0.85],
        "ead_ratio": [0.60],
        "interest_received": [2000.0],
        "late_fees_received": [50.0],
        "term_months": [36],
        "realized_loss_proxy": [5100.0]

    })


@pytest.fixture
def assumptions():

    return {

        "annual_funding_cost": 0.05,
        "annual_servicing_cost": 0.01,
        "acquisition_cost": 125,
        "average_balance_ratio": 0.55

    }


def test_ead_proxy(loan):

    result = calculate_historical_loss(loan)

    assert result.loc[0, "ead_proxy"] == 6000


def test_net_recoveries(loan):

    result = calculate_historical_loss(loan)

    assert result.loc[0, "net_recoveries"] == 900


def test_net_loss(loan):

    result = calculate_historical_loss(loan)

    assert result.loc[0, "net_credit_loss"] == 5100


def test_lgd(loan):

    result = estimate_parameters(
        calculate_historical_loss(loan)
    )

    assert result["lgd_proxy"] == pytest.approx(0.85)


def test_ead_ratio(loan):

    result = estimate_parameters(
        calculate_historical_loss(loan)
    )

    assert result["ead_ratio"] == pytest.approx(0.60)


def test_expected_loss(loan):

    result = calculate_expected_loss(loan)

    assert result.loc[
        0, "expected_loss"
    ] == pytest.approx(1020)


def test_expected_loss_rate(loan):

    result = calculate_expected_loss(loan)

    assert result.loc[
        0, "expected_loss_rate"
    ] == pytest.approx(0.102)


def test_invalid_probability(loan):

    loan.loc[0, "charge_off_probability"] = 1.5

    with pytest.raises(ValueError):
        calculate_expected_loss(loan)


def test_invalid_lgd(loan):

    loan.loc[0, "lgd_proxy"] = -1

    with pytest.raises(ValueError):
        calculate_expected_loss(loan)


def test_zero_probability(loan):

    loan.loc[0, "charge_off_probability"] = 0

    result = calculate_expected_loss(loan)

    assert result.loc[0, "expected_loss"] == 0


def test_invalid_funded_amount(loan):

    loan.loc[0, "funded_amount"] = 0

    with pytest.raises(ValueError):
        calculate_historical_loss(loan)


def test_funding_cost(loan, assumptions):

    result = calculate_profitability(
        calculate_expected_loss(loan),
        assumptions
    )

    assert result.loc[
        0, "funding_cost"
    ] == pytest.approx(825)


def test_servicing_cost(loan, assumptions):

    result = calculate_profitability(
        calculate_expected_loss(loan),
        assumptions
    )

    assert result.loc[
        0, "servicing_cost"
    ] == pytest.approx(165)


def test_gross_revenue(loan, assumptions):

    result = calculate_profitability(
        calculate_expected_loss(loan),
        assumptions
    )

    assert result.loc[0, "gross_revenue"] == 2050


def test_adjusted_contribution(loan, assumptions):

    result = calculate_profitability(
        calculate_expected_loss(loan),
        assumptions
    )

    assert result.loc[
        0, "expected_loss_adjusted_contribution"
    ] == pytest.approx(-85)


def test_preserve_input(loan):

    original = loan.copy(deep=True)

    calculate_historical_loss(loan)

    pd.testing.assert_frame_equal(loan, original)
