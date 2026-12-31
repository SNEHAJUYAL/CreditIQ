BEGIN;

-- Validate existing status mappings.

DO $$
BEGIN

    IF EXISTS (
        SELECT 1
        FROM staging.loans s
        JOIN core.dim_loan_status d
            ON s.loan_status = d.loan_status
        WHERE s.default_flag
            IS DISTINCT FROM d.default_flag
        OR s.is_resolved
            IS DISTINCT FROM d.is_resolved
    ) THEN
        RAISE EXCEPTION 'Loan status mapping mismatch';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM staging.loans s
        LEFT JOIN core.dim_date d
            ON s.issue_date = d.full_date
        WHERE d.date_key IS NULL
    ) THEN
        RAISE EXCEPTION 'Missing calendar dimension key';
    END IF;

END $$;


INSERT INTO core.fact_loans (

    loan_id,
    issue_date_key,
    grade_key,
    purpose_key,
    geography_key,
    borrower_profile_key,
    status_key,

    loan_amount,
    funded_amount,
    funded_amount_inv,
    annual_income,
    interest_rate,
    installment,
    term_months,

    fico_midpoint,
    credit_history_years,
    dti,
    loan_to_income,
    installment_to_income,
    revolving_utilization,
    revolving_balance,

    open_accounts,
    total_accounts,
    delinquencies_2yrs,
    inquiries_6months,
    public_records,

    total_payment,
    principal_received,
    interest_received,
    late_fees_received,
    recoveries,
    collection_recovery_fee,
    outstanding_principal,

    default_flag,
    is_resolved,
    dti_anomaly_flag,
    income_anomaly_flag

)

SELECT

    s.loan_id,
    d.date_key,
    g.grade_key,
    p.purpose_key,
    geo.geography_key,
    b.borrower_profile_key,
    st.status_key,

    s.loan_amount,
    s.funded_amount,
    s.funded_amount_inv,
    s.annual_income,
    s.interest_rate,
    s.installment,
    s.term_months,

    s.fico_midpoint,
    s.credit_history_years,
    s.dti,
    s.loan_to_income,
    s.installment_to_income,
    s.revolving_utilization,
    s.revolving_balance,

    s.open_accounts,
    s.total_accounts,
    s.delinquencies_2yrs,
    s.inquiries_6months,
    s.public_records,

    s.total_payment,
    s.principal_received,
    s.interest_received,
    s.late_fees_received,
    s.recoveries,
    s.collection_recovery_fee,
    s.outstanding_principal,

    s.default_flag,
    s.is_resolved,
    s.dti_anomaly_flag,
    s.income_anomaly_flag

FROM staging.loans s

JOIN core.dim_date d
    ON s.issue_date = d.full_date

LEFT JOIN core.dim_credit_grade g
    ON s.sub_grade = g.sub_grade

LEFT JOIN core.dim_purpose p
    ON s.purpose = p.purpose

LEFT JOIN core.dim_geography geo
    ON s.state_code = geo.state_code

JOIN core.dim_borrower_profile b
    ON s.home_ownership = b.home_ownership
    AND s.employment_length = b.employment_length
    AND s.application_type = b.application_type
    AND s.verification_status = b.verification_status

JOIN core.dim_loan_status st
    ON s.loan_status = st.loan_status

ON CONFLICT (loan_id) DO NOTHING;


-- Validate staged records against loaded facts.

DO $$
BEGIN

    IF EXISTS (
        SELECT 1
        FROM staging.loans s
        LEFT JOIN core.fact_loans f
            ON s.loan_id = f.loan_id
        WHERE f.loan_id IS NULL
        OR s.loan_amount IS DISTINCT FROM f.loan_amount
        OR s.default_flag IS DISTINCT FROM f.default_flag
        OR s.is_resolved IS DISTINCT FROM f.is_resolved
    ) THEN

        RAISE EXCEPTION 'Fact reconciliation failed';

    END IF;

END $$;

COMMIT;

ANALYZE core.fact_loans;
