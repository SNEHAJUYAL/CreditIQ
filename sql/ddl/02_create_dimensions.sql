BEGIN;

CREATE TABLE IF NOT EXISTS core.dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date DATE NOT NULL UNIQUE,
    year SMALLINT NOT NULL,
    quarter SMALLINT NOT NULL,
    month SMALLINT NOT NULL,
    month_name VARCHAR(15),
    year_month VARCHAR(7),
    year_quarter VARCHAR(7),
    day_of_week SMALLINT,
    is_weekend BOOLEAN
);

CREATE TABLE IF NOT EXISTS core.dim_credit_grade (
    grade_key INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    grade VARCHAR(5) NOT NULL,
    sub_grade VARCHAR(10) NOT NULL UNIQUE,
    grade_rank SMALLINT,
    risk_band VARCHAR(30)
);

CREATE TABLE IF NOT EXISTS core.dim_purpose (
    purpose_key INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    purpose VARCHAR(100) NOT NULL UNIQUE,
    purpose_group VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS core.dim_geography (
    geography_key INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    state_code VARCHAR(5) NOT NULL UNIQUE,
    state_name VARCHAR(100),
    region VARCHAR(50)
);

CREATE TABLE IF NOT EXISTS core.dim_borrower_profile (
    borrower_profile_key BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    home_ownership VARCHAR(50) NOT NULL,
    employment_length VARCHAR(50) NOT NULL,
    application_type VARCHAR(50) NOT NULL,
    verification_status VARCHAR(50) NOT NULL,
    UNIQUE (
        home_ownership,
        employment_length,
        application_type,
        verification_status
    )
);

CREATE TABLE IF NOT EXISTS core.dim_loan_status (
    status_key INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    loan_status VARCHAR(150) NOT NULL UNIQUE,
    outcome_category VARCHAR(30),
    is_resolved BOOLEAN NOT NULL,
    default_flag SMALLINT,
    CHECK (default_flag IN (0, 1)),
    CHECK (is_resolved = (default_flag IS NOT NULL))
);

COMMIT;
