BEGIN;

-- Credit grade dimension

INSERT INTO core.dim_credit_grade (
    grade,
    sub_grade,
    grade_rank,
    risk_band
)
SELECT DISTINCT
    grade,
    sub_grade,
    ASCII(grade) - ASCII('A') + 1,
    CASE
        WHEN grade IN ('A', 'B') THEN 'Low'
        WHEN grade IN ('C', 'D') THEN 'Medium'
        WHEN grade IN ('E', 'F', 'G') THEN 'High'
        ELSE 'Unknown'
    END
FROM staging.loans
WHERE grade IN ('A','B','C','D','E','F','G')
AND sub_grade IS NOT NULL
ON CONFLICT (sub_grade) DO NOTHING;


-- Loan purpose dimension

INSERT INTO core.dim_purpose (
    purpose,
    purpose_group
)
SELECT DISTINCT
    purpose,
    CASE
        WHEN purpose IN (
            'debt_consolidation',
            'credit_card'
        ) THEN 'Debt Management'

        WHEN purpose IN (
            'house',
            'home_improvement'
        ) THEN 'Housing'

        WHEN purpose = 'small_business'
            THEN 'Business'

        WHEN purpose IN (
            'car',
            'major_purchase'
        ) THEN 'Asset Purchase'

        ELSE 'Personal and Other'
    END
FROM staging.loans
WHERE purpose IS NOT NULL
ON CONFLICT (purpose) DO NOTHING;


-- Geography dimension

INSERT INTO core.dim_geography (
    state_code
)
SELECT DISTINCT state_code
FROM staging.loans
WHERE state_code IS NOT NULL
ON CONFLICT (state_code) DO NOTHING;


-- Borrower profile dimension

INSERT INTO core.dim_borrower_profile (
    home_ownership,
    employment_length,
    application_type,
    verification_status
)
SELECT DISTINCT
    home_ownership,
    employment_length,
    application_type,
    verification_status
FROM staging.loans
ON CONFLICT (
    home_ownership,
    employment_length,
    application_type,
    verification_status
) DO NOTHING;


-- Loan status dimension

INSERT INTO core.dim_loan_status (
    loan_status,
    outcome_category,
    is_resolved,
    default_flag
)
SELECT DISTINCT
    loan_status,
    outcome_category,
    is_resolved,
    default_flag
FROM staging.loans
ON CONFLICT (loan_status) DO NOTHING;


COMMIT;
