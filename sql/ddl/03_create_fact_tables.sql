BEGIN;

CREATE TABLE IF NOT EXISTS core.fact_loans (

    loan_id TEXT PRIMARY KEY,

    issue_date_key INTEGER NOT NULL
        REFERENCES core.dim_date(date_key),

    grade_key INTEGER
        REFERENCES core.dim_credit_grade(grade_key),

    purpose_key INTEGER
        REFERENCES core.dim_purpose(purpose_key),

    geography_key INTEGER
        REFERENCES core.dim_geography(geography_key),

    borrower_profile_key BIGINT
        REFERENCES core.dim_borrower_profile(borrower_profile_key),

    status_key INTEGER NOT NULL
        REFERENCES core.dim_loan_status(status_key),

    -- Origination measures
    loan_amount NUMERIC(14,2) NOT NULL,
    funded_amount NUMERIC(14,2),
    funded_amount_inv NUMERIC(14,2),
    annual_income NUMERIC(18,2),
    interest_rate NUMERIC(8,4),
    installment NUMERIC(14,2),
    term_months SMALLINT,

    -- Credit risk attributes
    fico_midpoint NUMERIC(8,2),
    credit_history_years NUMERIC(10,4),
    dti NUMERIC(12,4),
    loan_to_income NUMERIC(18,4),
    installment_to_income NUMERIC(18,4),
    revolving_utilization NUMERIC(12,4),
    revolving_balance NUMERIC(18,2),
    open_accounts INTEGER,
    total_accounts INTEGER,
    delinquencies_2yrs INTEGER,
    inquiries_6months INTEGER,
    public_records INTEGER,

    -- Observed repayment outcomes
    total_payment NUMERIC(18,2),
    principal_received NUMERIC(18,2),
    interest_received NUMERIC(18,2),
    late_fees_received NUMERIC(18,2),
    recoveries NUMERIC(18,2),
    collection_recovery_fee NUMERIC(18,2),
    outstanding_principal NUMERIC(18,2),

    -- Outcome labels
    default_flag SMALLINT,
    is_resolved BOOLEAN NOT NULL,

    -- Data quality flags
    dti_anomaly_flag SMALLINT DEFAULT 0,
    income_anomaly_flag SMALLINT DEFAULT 0,

    -- Audit metadata
    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CHECK (loan_amount > 0),
    CHECK (term_months IN (36, 60)),
    CHECK (default_flag IN (0, 1)),
    CHECK (is_resolved = (default_flag IS NOT NULL)),
    CHECK (interest_rate BETWEEN 0 AND 100),
    CHECK (dti BETWEEN 0 AND 100)
);

CREATE TABLE IF NOT EXISTS risk.fact_risk_scores (

    score_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    loan_id TEXT NOT NULL
        REFERENCES core.fact_loans(loan_id),

    model_name VARCHAR(100) NOT NULL,
    model_version VARCHAR(50) NOT NULL,
    score_date DATE NOT NULL,

    probability_of_default NUMERIC(12,8) NOT NULL,
    loss_given_default NUMERIC(12,8),
    exposure_at_default NUMERIC(18,2),

    risk_band VARCHAR(30),

    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (loan_id, model_name, model_version, score_date),

    CHECK (probability_of_default BETWEEN 0 AND 1),
    CHECK (loss_given_default BETWEEN 0 AND 1),
    CHECK (exposure_at_default >= 0)
);

CREATE TABLE IF NOT EXISTS risk.fact_expected_loss (

    score_id BIGINT PRIMARY KEY
        REFERENCES risk.fact_risk_scores(score_id),

    expected_loss NUMERIC(18,2) NOT NULL,
    expected_loss_rate NUMERIC(12,8),

    calculated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CHECK (expected_loss >= 0),
    CHECK (expected_loss_rate >= 0)
);

CREATE TABLE IF NOT EXISTS finance.fact_profitability (

    loan_id TEXT NOT NULL
        REFERENCES core.fact_loans(loan_id),

    scenario VARCHAR(50) NOT NULL,
    calculation_version VARCHAR(50) NOT NULL,

    interest_revenue NUMERIC(18,2),
    fee_revenue NUMERIC(18,2),
    funding_cost NUMERIC(18,2),
    servicing_cost NUMERIC(18,2),
    acquisition_cost NUMERIC(18,2),
    credit_loss NUMERIC(18,2),

    net_profit NUMERIC(18,2),
    return_on_loan NUMERIC(18,8),

    calculated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (loan_id, scenario, calculation_version)
);

CREATE TABLE IF NOT EXISTS macro.fact_macro_indicators (

    observation_date DATE NOT NULL,
    series_id VARCHAR(50) NOT NULL,
    indicator_name VARCHAR(150) NOT NULL,
    indicator_value NUMERIC(20,8),
    unit VARCHAR(100),
    source VARCHAR(100) DEFAULT 'FRED',

    PRIMARY KEY (observation_date, series_id)
);

CREATE TABLE IF NOT EXISTS macro.fact_stress_scenarios (

    scenario_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    scenario_name VARCHAR(50) NOT NULL,
    forecast_date DATE NOT NULL,
    model_version VARCHAR(50) NOT NULL,

    unemployment_rate NUMERIC(10,4),
    interest_rate NUMERIC(10,4),
    inflation_rate NUMERIC(10,4),

    projected_pd NUMERIC(12,8),
    projected_lgd NUMERIC(12,8),
    projected_ead NUMERIC(20,2),
    projected_expected_loss NUMERIC(20,2),

    UNIQUE (scenario_name, forecast_date, model_version),

    CHECK (projected_pd BETWEEN 0 AND 1),
    CHECK (projected_lgd BETWEEN 0 AND 1)
);

COMMIT;
