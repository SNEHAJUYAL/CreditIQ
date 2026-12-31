
WITH metrics AS (

    SELECT
        COUNT(*) AS total_records,

        COUNT(DISTINCT loan_id) AS unique_records,

        SUM(loan_amount) AS total_originations,

        COUNT(*) FILTER (
            WHERE default_flag = 1
        ) AS charged_off,

        COUNT(*) FILTER (
            WHERE default_flag = 0
        ) AS fully_paid,

        COUNT(*) FILTER (
            WHERE default_flag IS NULL
        ) AS unresolved,

        COUNT(*) FILTER (
            WHERE loan_amount <= 0
        ) AS invalid_amounts,

        COUNT(*) FILTER (
            WHERE grade_key IS NULL
        ) AS missing_grades,

        COUNT(*) FILTER (
            WHERE purpose_key IS NULL
        ) AS missing_purposes,

        COUNT(*) FILTER (
            WHERE geography_key IS NULL
        ) AS missing_geography,

        COUNT(*) FILTER (
            WHERE borrower_profile_key IS NULL
        ) AS missing_profiles,

        COUNT(*) FILTER (
            WHERE status_key IS NULL
        ) AS missing_status,

        COUNT(*) FILTER (
            WHERE dti_anomaly_flag = 1
        ) AS dti_anomalies,

        COUNT(*) FILTER (
            WHERE income_anomaly_flag = 1
        ) AS income_anomalies

    FROM core.fact_loans
)

SELECT
    check_name,
    actual_value,
    expected_value,

    CASE
        WHEN actual_value = expected_value
        THEN 'PASS'
        ELSE 'REVIEW'
    END AS result

FROM metrics

CROSS JOIN LATERAL (

    VALUES

    ('DQ001 Total records',
        total_records, 2260668),

    ('DQ002 Unique loan IDs',
        unique_records, 2260668),

    ('DQ003 Total originations',
        total_originations, 34016115925.00),

    ('DQ004 Charged-off loans',
        charged_off, 268559),

    ('DQ005 Fully paid loans',
        fully_paid, 1076751),

    ('DQ006 Other loan statuses',
        unresolved, 915358),

    ('DQ007 Invalid loan amounts',
        invalid_amounts, 0),

    ('DQ008 Missing grade keys',
        missing_grades, 0),

    ('DQ009 Missing purpose keys',
        missing_purposes, 0),

    ('DQ010 Missing geography keys',
        missing_geography, 0),

    ('DQ011 Missing borrower profiles',
        missing_profiles, 0),

    ('DQ012 Missing status keys',
        missing_status, 0),

    ('DQ013 DTI anomalies',
        dti_anomalies, 4274),

    ('DQ014 Income anomalies',
        income_anomalies, 1671)

) AS checks(
    check_name,
    actual_value,
    expected_value
)

ORDER BY check_name;

