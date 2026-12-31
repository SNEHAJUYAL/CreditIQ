
BEGIN;

CREATE TABLE IF NOT EXISTS risk.model_evaluation_scores (

    loan_id TEXT NOT NULL
        REFERENCES core.fact_loans(loan_id),

    model_version VARCHAR(50) NOT NULL,

    evaluation_year SMALLINT NOT NULL,

    charge_off_probability NUMERIC(12,8) NOT NULL,

    raw_probability NUMERIC(12,8) NOT NULL,

    risk_decile SMALLINT NOT NULL,

    lgd_proxy NUMERIC(12,8) NOT NULL,

    ead_ratio NUMERIC(12,8) NOT NULL,

    estimated_ead NUMERIC(18,2) NOT NULL,

    expected_loss NUMERIC(18,2) NOT NULL,

    expected_loss_rate NUMERIC(12,8) NOT NULL,

    realized_loss_proxy NUMERIC(18,2) NOT NULL,

    parameter_source VARCHAR(50),

    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (
        loan_id,
        model_version,
        evaluation_year
    ),

    CHECK (charge_off_probability BETWEEN 0 AND 1),
    CHECK (raw_probability BETWEEN 0 AND 1),
    CHECK (risk_decile BETWEEN 1 AND 10),
    CHECK (lgd_proxy BETWEEN 0 AND 1),
    CHECK (ead_ratio BETWEEN 0 AND 1),
    CHECK (estimated_ead >= 0),
    CHECK (expected_loss >= 0),
    CHECK (realized_loss_proxy >= 0)

);


CREATE TABLE IF NOT EXISTS finance.scenario_results (

    loan_id TEXT NOT NULL
        REFERENCES core.fact_loans(loan_id),

    model_version VARCHAR(50) NOT NULL,

    evaluation_year SMALLINT NOT NULL,

    scenario VARCHAR(50) NOT NULL,

    gross_revenue NUMERIC(18,2) NOT NULL,

    funding_cost NUMERIC(18,2) NOT NULL,

    servicing_cost NUMERIC(18,2) NOT NULL,

    acquisition_cost NUMERIC(18,2) NOT NULL,

    total_operating_cost NUMERIC(18,2) NOT NULL,

    pre_loss_contribution NUMERIC(18,2) NOT NULL,

    expected_loss_adjusted_contribution
        NUMERIC(18,2) NOT NULL,

    realized_loss_adjusted_contribution
        NUMERIC(18,2) NOT NULL,

    return_on_funded_pct NUMERIC(18,6) NOT NULL,

    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (
        loan_id,
        model_version,
        evaluation_year,
        scenario
    ),

    FOREIGN KEY (
        loan_id,
        model_version,
        evaluation_year
    )

    REFERENCES risk.model_evaluation_scores (
        loan_id,
        model_version,
        evaluation_year
    ),

    CHECK (
        scenario IN (
            'optimistic',
            'baseline',
            'adverse'
        )
    )

);


CREATE INDEX IF NOT EXISTS idx_model_probability
ON risk.model_evaluation_scores(
    charge_off_probability
);

CREATE INDEX IF NOT EXISTS idx_model_risk_decile
ON risk.model_evaluation_scores(
    risk_decile
);

CREATE INDEX IF NOT EXISTS idx_finance_scenario
ON finance.scenario_results(
    scenario
);

COMMIT;

