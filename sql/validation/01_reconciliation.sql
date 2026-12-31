\echo 'CREDITIQ DATABASE RECONCILIATION'

WITH source AS (

    SELECT
        COUNT(*) AS records,
        SUM(loan_amount) AS loan_amount,
        COUNT(*) FILTER (
            WHERE default_flag = 1
        ) AS defaults,
        COUNT(*) FILTER (
            WHERE is_resolved
        ) AS resolved
    FROM staging.loans

),

warehouse AS (

    SELECT
        COUNT(*) AS records,
        SUM(f.loan_amount) AS loan_amount,
        COUNT(*) FILTER (
            WHERE f.default_flag = 1
        ) AS defaults,
        COUNT(*) FILTER (
            WHERE f.is_resolved
        ) AS resolved
    FROM core.fact_loans f
    JOIN staging.loans s
        ON f.loan_id = s.loan_id

)

SELECT
    'Record Count' AS metric,
    source.records::NUMERIC AS source_value,
    warehouse.records::NUMERIC AS database_value,
    CASE
        WHEN source.records = warehouse.records
        THEN 'PASS' ELSE 'FAIL'
    END AS status
FROM source, warehouse

UNION ALL

SELECT
    'Loan Amount',
    source.loan_amount,
    warehouse.loan_amount,
    CASE
        WHEN source.loan_amount = warehouse.loan_amount
        THEN 'PASS' ELSE 'FAIL'
    END
FROM source, warehouse

UNION ALL

SELECT
    'Charged Off',
    source.defaults,
    warehouse.defaults,
    CASE
        WHEN source.defaults = warehouse.defaults
        THEN 'PASS' ELSE 'FAIL'
    END
FROM source, warehouse

UNION ALL

SELECT
    'Resolved Loans',
    source.resolved,
    warehouse.resolved,
    CASE
        WHEN source.resolved = warehouse.resolved
        THEN 'PASS' ELSE 'FAIL'
    END
FROM source, warehouse;


\echo 'DIMENSION COUNTS'

SELECT 'Calendar' AS dimension, COUNT(*) AS records
FROM core.dim_date

UNION ALL
SELECT 'Credit Grade', COUNT(*)
FROM core.dim_credit_grade

UNION ALL
SELECT 'Purpose', COUNT(*)
FROM core.dim_purpose

UNION ALL
SELECT 'Geography', COUNT(*)
FROM core.dim_geography

UNION ALL
SELECT 'Borrower Profile', COUNT(*)
FROM core.dim_borrower_profile

UNION ALL
SELECT 'Loan Status', COUNT(*)
FROM core.dim_loan_status;


\echo 'DATA INTEGRITY CHECKS'

SELECT

    COUNT(*) AS total_loans,

    COUNT(*) - COUNT(DISTINCT loan_id)
        AS duplicate_ids,

    COUNT(*) FILTER (
        WHERE grade_key IS NULL
    ) AS missing_grade_keys,

    COUNT(*) FILTER (
        WHERE purpose_key IS NULL
    ) AS missing_purpose_keys,

    COUNT(*) FILTER (
        WHERE geography_key IS NULL
    ) AS missing_geography_keys,

    COUNT(*) FILTER (
        WHERE borrower_profile_key IS NULL
    ) AS missing_borrower_keys,

    COUNT(*) FILTER (
        WHERE status_key IS NULL
    ) AS missing_status_keys

FROM core.fact_loans;
