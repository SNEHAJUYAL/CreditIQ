from src.config import load_config


def test_project_name():
    config = load_config()

    assert config["project"]["name"] == "CreditIQ"


def test_loan_term():
    config = load_config()

    assert config["data"]["loan_term_months"] == 36


def test_date_range():
    config = load_config()

    assert (
        config["data"]["start_year"]
        <= config["data"]["end_year"]
    )


def test_production_use_disabled():
    config = load_config()

    assert config["governance"]["production_use"] is False