
CREATE OR REPLACE VIEW analytics.vw_model_cohorts AS

SELECT

    d.year AS issue_year,

    f.term_months,

    COUNT(*) AS total_loans,

    COUNT(*) FILTER (
        WHERE f.default_flag = 0
    ) AS fully_paid,

    COUNT(*) FILTER (
        WHERE f.default_flag = 1
    ) AS charged_off,

    COUNT(*) FILTER (
        WHERE f.default_flag IS NULL
    ) AS other_statuses,

    COUNT(*) FILTER (
        WHERE f.is_resolved
    ) AS resolved_loans,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE f.is_resolved
        ) / NULLIF(COUNT(*),0),
        4
    ) AS resolution_rate_pct,

    ROUND(
        AVG(f.default_flag::NUMERIC) * 100,
        4
    ) AS charge_off_rate_pct,

    ROUND(
        AVG(f.fico_midpoint),2
    ) AS avg_fico,

    ROUND(
        AVG(f.dti),2
    ) AS avg_dti,

    ROUND(
        AVG(f.interest_rate),2
    ) AS avg_interest_rate,

    SUM(f.loan_amount) AS total_originations

FROM core.fact_loans f

JOIN core.dim_date d
    ON f.issue_date_key = d.date_key

GROUP BY
    d.year,
    f.term_months;

