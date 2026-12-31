CREATE TABLE IF NOT EXISTS staging.loans (

    loan_id TEXT PRIMARY KEY,
    issue_date DATE NOT NULL,

    grade TEXT,
    sub_grade TEXT,
    purpose TEXT,
    state_code TEXT,

    home_ownership TEXT,
    employment_length TEXT,
    application_type TEXT,
    verification_status TEXT,

    loan_status TEXT NOT NULL,
    outcome_category TEXT,

    loan_amount NUMERIC(14,2) NOT NULL,
    funded_amount NUMERIC(14,2),
    funded_amount_inv NUMERIC(14,2),
    annual_income NUMERIC(18,2),
    interest_rate NUMERIC(8,4),
    installment NUMERIC(14,2),
    term_months SMALLINT,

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

    total_payment NUMERIC(18,2),
    principal_received NUMERIC(18,2),
    interest_received NUMERIC(18,2),
    late_fees_received NUMERIC(18,2),
    recoveries NUMERIC(18,2),
    collection_recovery_fee NUMERIC(18,2),
    outstanding_principal NUMERIC(18,2),

    default_flag SMALLINT,
    is_resolved BOOLEAN NOT NULL,

    dti_anomaly_flag SMALLINT,
    income_anomaly_flag SMALLINT,

    CHECK (default_flag IN (0, 1)),
    CHECK (is_resolved = (default_flag IS NOT NULL))
);
