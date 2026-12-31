
BEGIN;

-- =====================================================
-- 1. EXECUTIVE PORTFOLIO KPIs
-- =====================================================

CREATE OR REPLACE VIEW analytics.vw_executive_kpis AS

SELECT

    COUNT(*) AS total_loans,

    SUM(loan_amount) AS total_originations,

    SUM(funded_amount) AS total_funded,

    ROUND(AVG(loan_amount),2) AS avg_loan_amount,

    ROUND(AVG(annual_income),2) AS avg_annual_income,

    ROUND(AVG(interest_rate),2) AS avg_interest_rate,

    ROUND(AVG(fico_midpoint),2) AS avg_fico,

    ROUND(AVG(dti),2) AS avg_dti,

    ROUND(
        SUM(loan_amount * interest_rate)
        / NULLIF(
            SUM(loan_amount) FILTER (
                WHERE interest_rate IS NOT NULL
            ),0
        ),2
    ) AS weighted_interest_rate,

    COUNT(*) FILTER (
        WHERE default_flag = 1
    ) AS charged_off_loans,

    COUNT(*) FILTER (
        WHERE default_flag = 0
    ) AS fully_paid_loans,

    COUNT(*) FILTER (
        WHERE NOT is_resolved
    ) AS other_status_loans,

    ROUND(
        AVG(default_flag::NUMERIC)*100,4
    ) AS charge_off_rate_pct,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE is_resolved
        ) / NULLIF(COUNT(*),0),2
    ) AS resolution_rate_pct,

    SUM(interest_received) AS interest_received,

    SUM(principal_received) AS principal_received,

    SUM(recoveries) AS total_recoveries,

    SUM(outstanding_principal) AS outstanding_principal

FROM core.fact_loans;


-- =====================================================
-- 2. YEARLY VINTAGE ANALYSIS
-- =====================================================

CREATE OR REPLACE VIEW analytics.vw_yearly_vintage AS

WITH yearly AS (

    SELECT

        d.year AS issue_year,

        COUNT(*) AS total_loans,

        SUM(f.loan_amount) AS originations,

        COUNT(*) FILTER (
            WHERE f.is_resolved
        ) AS resolved_loans,

        COUNT(*) FILTER (
            WHERE f.default_flag = 1
        ) AS charged_off_loans,

        ROUND(
            AVG(f.default_flag::NUMERIC)*100,4
        ) AS charge_off_rate_pct,

        ROUND(
            100.0 * COUNT(*) FILTER (
                WHERE f.is_resolved
            ) / COUNT(*),2
        ) AS resolution_rate_pct,

        ROUND(AVG(f.fico_midpoint),2) AS avg_fico,

        ROUND(AVG(f.interest_rate),2) AS avg_interest_rate

    FROM core.fact_loans f

    JOIN core.dim_date d
        ON f.issue_date_key = d.date_key

    GROUP BY d.year
)

SELECT

    *,

    ROUND(
        100.0 * (
            originations
            - LAG(originations) OVER (ORDER BY issue_year)
        )
        / NULLIF(
            LAG(originations) OVER (ORDER BY issue_year),
            0
        ),2
    ) AS yoy_origination_growth_pct,

    ROUND(
        charge_off_rate_pct
        - LAG(charge_off_rate_pct)
        OVER (ORDER BY issue_year),4
    ) AS charge_off_change_pp,

    SUM(originations) OVER (
        ORDER BY issue_year
    ) AS cumulative_originations

FROM yearly;


-- =====================================================
-- 3. CREDIT GRADE PERFORMANCE
-- =====================================================

CREATE OR REPLACE VIEW analytics.vw_grade_risk AS

WITH grades AS (

    SELECT

        COALESCE(g.grade,'Unknown') AS grade,

        COUNT(*) AS total_loans,

        SUM(f.loan_amount) AS originations,

        COUNT(*) FILTER (
            WHERE f.is_resolved
        ) AS resolved_loans,

        COUNT(*) FILTER (
            WHERE f.default_flag = 1
        ) AS charged_off_loans,

        ROUND(
            AVG(f.default_flag::NUMERIC)*100,4
        ) AS charge_off_rate_pct,

        ROUND(AVG(f.interest_rate),2) AS avg_interest_rate,

        ROUND(AVG(f.fico_midpoint),2) AS avg_fico,

        ROUND(AVG(f.dti),2) AS avg_dti,

        ROUND(AVG(f.loan_amount),2) AS avg_loan_amount

    FROM core.fact_loans f

    LEFT JOIN core.dim_credit_grade g
        ON f.grade_key = g.grade_key

    GROUP BY g.grade
)

SELECT

    *,

    ROUND(
        100.0 * originations
        / NULLIF(SUM(originations) OVER (),0),2
    ) AS portfolio_share_pct,

    ROUND(
        100.0 * charged_off_loans
        / NULLIF(SUM(charged_off_loans) OVER (),0),2
    ) AS charge_off_contribution_pct,

    DENSE_RANK() OVER (
        ORDER BY charge_off_rate_pct DESC NULLS LAST
    ) AS risk_rank

FROM grades;


-- =====================================================
-- 4. GEOGRAPHIC CONCENTRATION
-- =====================================================

CREATE OR REPLACE VIEW analytics.vw_state_performance AS

WITH states AS (

    SELECT

        COALESCE(g.state_code,'Unknown') AS state_code,

        COUNT(*) AS total_loans,

        SUM(f.loan_amount) AS originations,

        COUNT(*) FILTER (
            WHERE f.is_resolved
        ) AS resolved_loans,

        COUNT(*) FILTER (
            WHERE f.default_flag = 1
        ) AS charged_off_loans,

        ROUND(
            AVG(f.default_flag::NUMERIC)*100,4
        ) AS charge_off_rate_pct,

        ROUND(AVG(f.annual_income),2) AS avg_income,

        ROUND(AVG(f.fico_midpoint),2) AS avg_fico,

        ROUND(AVG(f.loan_amount),2) AS avg_loan_amount

    FROM core.fact_loans f

    LEFT JOIN core.dim_geography g
        ON f.geography_key = g.geography_key

    GROUP BY g.state_code
)

SELECT

    *,

    ROUND(
        100.0 * originations
        / NULLIF(SUM(originations) OVER (),0),2
    ) AS portfolio_share_pct,

    DENSE_RANK() OVER (
        ORDER BY originations DESC
    ) AS volume_rank,

    DENSE_RANK() OVER (
        ORDER BY charge_off_rate_pct DESC NULLS LAST
    ) AS risk_rank

FROM states;


-- =====================================================
-- 5. LOAN PURPOSE PERFORMANCE
-- =====================================================

CREATE OR REPLACE VIEW analytics.vw_purpose_performance AS

SELECT

    COALESCE(p.purpose,'Unknown') AS purpose,

    p.purpose_group,

    COUNT(*) AS total_loans,

    SUM(f.loan_amount) AS originations,

    ROUND(AVG(f.loan_amount),2) AS avg_loan_amount,

    ROUND(AVG(f.interest_rate),2) AS avg_interest_rate,

    ROUND(AVG(f.dti),2) AS avg_dti,

    ROUND(AVG(f.fico_midpoint),2) AS avg_fico,

    COUNT(*) FILTER (
        WHERE f.is_resolved
    ) AS resolved_loans,

    COUNT(*) FILTER (
        WHERE f.default_flag = 1
    ) AS charged_off_loans,

    ROUND(
        AVG(f.default_flag::NUMERIC)*100,4
    ) AS charge_off_rate_pct,

    SUM(f.interest_received) AS interest_received,

    SUM(f.recoveries) AS total_recoveries

FROM core.fact_loans f

LEFT JOIN core.dim_purpose p
    ON f.purpose_key = p.purpose_key

GROUP BY p.purpose, p.purpose_group;

COMMIT;


BEGIN;

-- =====================================================
-- 6. BORROWER SEGMENTATION
-- =====================================================

CREATE OR REPLACE VIEW analytics.vw_borrower_segments AS

WITH segments AS (

    SELECT

        loan_id,
        loan_amount,
        annual_income,
        interest_rate,
        default_flag,
        is_resolved,

        CASE
            WHEN fico_midpoint IS NULL THEN 'Unknown'
            WHEN fico_midpoint < 580 THEN 'Poor'
            WHEN fico_midpoint < 670 THEN 'Fair'
            WHEN fico_midpoint < 740 THEN 'Good'
            WHEN fico_midpoint < 800 THEN 'Very Good'
            ELSE 'Exceptional'
        END AS fico_band,

        CASE
            WHEN annual_income IS NULL
                OR annual_income <= 0 THEN 'Unknown'
            WHEN annual_income < 30000 THEN 'Below 30K'
            WHEN annual_income < 60000 THEN '30K-60K'
            WHEN annual_income < 100000 THEN '60K-100K'
            WHEN annual_income < 150000 THEN '100K-150K'
            ELSE '150K+'
        END AS income_band,

        CASE
            WHEN dti IS NULL THEN 'Unknown'
            WHEN dti < 10 THEN 'Very Low'
            WHEN dti < 20 THEN 'Low'
            WHEN dti < 30 THEN 'Moderate'
            WHEN dti < 40 THEN 'High'
            ELSE 'Very High'
        END AS dti_band

    FROM core.fact_loans
)

SELECT

    fico_band,

    income_band,

    dti_band,

    COUNT(*) AS total_loans,

    SUM(loan_amount) AS originations,

    ROUND(AVG(loan_amount),2) AS avg_loan_amount,

    ROUND(AVG(interest_rate),2) AS avg_interest_rate,

    COUNT(*) FILTER (
        WHERE is_resolved
    ) AS resolved_loans,

    COUNT(*) FILTER (
        WHERE default_flag = 1
    ) AS charged_off_loans,

    ROUND(
        AVG(default_flag::NUMERIC)*100,4
    ) AS charge_off_rate_pct

FROM segments

GROUP BY fico_band, income_band, dti_band;


-- =====================================================
-- 7. MONTHLY GROWTH AND ROLLING AVERAGES
-- =====================================================

CREATE OR REPLACE VIEW analytics.vw_monthly_trends AS

WITH monthly AS (

    SELECT

        DATE_TRUNC('month',d.full_date)::DATE AS issue_month,

        COUNT(*) AS total_loans,

        SUM(f.loan_amount) AS originations,

        ROUND(AVG(f.interest_rate),2) AS avg_interest_rate,

        COUNT(f.default_flag) AS resolved_loans,

        COUNT(*) FILTER (
            WHERE f.default_flag = 1
        ) AS charged_off_loans,

        ROUND(
            AVG(f.default_flag::NUMERIC)*100,4
        ) AS charge_off_rate_pct

    FROM core.fact_loans f

    JOIN core.dim_date d
        ON f.issue_date_key = d.date_key

    GROUP BY DATE_TRUNC('month',d.full_date)::DATE
),

calendar AS (

    SELECT generate_series(
        MIN(issue_month),
        MAX(issue_month),
        INTERVAL '1 month'
    )::DATE AS issue_month

    FROM monthly
),

series AS (

    SELECT

        c.issue_month,

        COALESCE(m.total_loans,0) AS total_loans,

        COALESCE(m.originations,0) AS originations,

        m.avg_interest_rate,

        COALESCE(m.resolved_loans,0) AS resolved_loans,

        COALESCE(m.charged_off_loans,0) AS charged_off_loans,

        m.charge_off_rate_pct

    FROM calendar c

    LEFT JOIN monthly m USING (issue_month)
)

SELECT

    *,

    ROUND(
        100.0 * (
            originations
            - LAG(originations) OVER (ORDER BY issue_month)
        )
        / NULLIF(
            LAG(originations) OVER (ORDER BY issue_month),0
        ),2
    ) AS mom_growth_pct,

    ROUND(
        AVG(originations) OVER (
            ORDER BY issue_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),2
    ) AS rolling_3m_originations,

    ROUND(
        AVG(originations) OVER (
            ORDER BY issue_month
            ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
        ),2
    ) AS rolling_12m_originations,

    SUM(originations) OVER (
        ORDER BY issue_month
    ) AS cumulative_originations

FROM series;


-- =====================================================
-- 8. LOAN TERM COMPARISON
-- =====================================================

CREATE OR REPLACE VIEW analytics.vw_term_analysis AS

SELECT

    term_months,

    COUNT(*) AS total_loans,

    SUM(loan_amount) AS originations,

    ROUND(AVG(loan_amount),2) AS avg_loan_amount,

    ROUND(AVG(installment),2) AS avg_installment,

    ROUND(AVG(interest_rate),2) AS avg_interest_rate,

    ROUND(AVG(fico_midpoint),2) AS avg_fico,

    ROUND(AVG(dti),2) AS avg_dti,

    COUNT(*) FILTER (
        WHERE is_resolved
    ) AS resolved_loans,

    COUNT(*) FILTER (
        WHERE default_flag = 1
    ) AS charged_off_loans,

    ROUND(
        AVG(default_flag::NUMERIC)*100,4
    ) AS charge_off_rate_pct,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE is_resolved
        ) / COUNT(*),2
    ) AS resolution_rate_pct,

    SUM(interest_received) AS interest_received

FROM core.fact_loans

GROUP BY term_months;


-- =====================================================
-- 9. RISK CONCENTRATION AND PARETO ANALYSIS
-- =====================================================

CREATE OR REPLACE VIEW analytics.vw_risk_pareto AS

WITH exposure AS (

    SELECT

        COALESCE(p.purpose,'Unknown') AS purpose,

        COUNT(*) AS charged_off_loans,

        SUM(f.loan_amount) AS charged_off_original_amount

    FROM core.fact_loans f

    LEFT JOIN core.dim_purpose p
        ON f.purpose_key = p.purpose_key

    WHERE f.default_flag = 1

    GROUP BY p.purpose
)

SELECT

    *,

    ROUND(
        100.0 * charged_off_original_amount
        / NULLIF(
            SUM(charged_off_original_amount) OVER (),0
        ),2
    ) AS contribution_pct,

    ROUND(
        100.0 * SUM(charged_off_original_amount) OVER (
            ORDER BY charged_off_original_amount DESC, purpose
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        )
        / NULLIF(
            SUM(charged_off_original_amount) OVER (),0
        ),2
    ) AS cumulative_contribution_pct

FROM exposure;

COMMIT;


BEGIN;

-- =====================================================
-- 10. RECOVERY ANALYSIS
-- =====================================================

CREATE OR REPLACE VIEW analytics.vw_recovery_analysis AS

WITH recovery AS (

    SELECT

        COALESCE(g.grade,'Unknown') AS grade,

        f.loan_id,

        f.funded_amount,

        f.principal_received,

        f.recoveries,

        f.collection_recovery_fee,

        CASE
            WHEN f.funded_amount IS NOT NULL
            AND f.principal_received IS NOT NULL
            THEN GREATEST(
                f.funded_amount - f.principal_received,0
            )
        END AS unrepaid_principal_proxy

    FROM core.fact_loans f

    LEFT JOIN core.dim_credit_grade g
        ON f.grade_key = g.grade_key

    WHERE f.default_flag = 1
)

SELECT

    grade,

    COUNT(*) AS charged_off_loans,

    SUM(funded_amount) AS total_funded,

    SUM(principal_received) AS principal_received,

    SUM(recoveries) AS gross_recoveries,

    SUM(collection_recovery_fee) AS recovery_fees,

    SUM(
        recoveries - collection_recovery_fee
    ) AS net_recoveries,

    SUM(unrepaid_principal_proxy)
        AS unrepaid_principal_proxy,

    ROUND(
        100.0 * SUM(recoveries) FILTER (
            WHERE unrepaid_principal_proxy > 0
        )
        / NULLIF(
            SUM(unrepaid_principal_proxy) FILTER (
                WHERE unrepaid_principal_proxy > 0
                AND recoveries IS NOT NULL
            ),0
        ),4
    ) AS gross_recovery_proxy_pct

FROM recovery

GROUP BY grade;


-- =====================================================
-- 11. DATA QUALITY MONITORING
-- =====================================================

CREATE OR REPLACE VIEW analytics.vw_data_quality AS

SELECT

    COUNT(*) AS total_records,

    COUNT(*) - COUNT(DISTINCT loan_id)
        AS duplicate_ids,

    COUNT(*) FILTER (
        WHERE dti_anomaly_flag = 1
    ) AS dti_anomalies,

    COUNT(*) FILTER (
        WHERE income_anomaly_flag = 1
    ) AS income_anomalies,

    COUNT(*) FILTER (
        WHERE fico_midpoint IS NULL
    ) AS missing_fico,

    COUNT(*) FILTER (
        WHERE dti IS NULL
    ) AS missing_dti,

    COUNT(*) FILTER (
        WHERE grade_key IS NULL
    ) AS missing_grade_keys,

    COUNT(*) FILTER (
        WHERE geography_key IS NULL
    ) AS missing_geography_keys,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE dti_anomaly_flag = 1
        ) / NULLIF(COUNT(*),0),4
    ) AS dti_anomaly_rate_pct,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE income_anomaly_flag = 1
        ) / NULLIF(COUNT(*),0),4
    ) AS income_anomaly_rate_pct

FROM core.fact_loans;


-- =====================================================
-- 12. POWER BI REPORTING LAYER
-- =====================================================

CREATE OR REPLACE VIEW analytics.vw_powerbi_portfolio AS

SELECT

    f.loan_id,

    d.full_date AS issue_date,

    d.year AS issue_year,

    d.quarter AS issue_quarter,

    d.month AS issue_month,

    d.year_month,

    g.grade,

    g.sub_grade,

    g.risk_band,

    p.purpose,

    p.purpose_group,

    geo.state_code,

    b.home_ownership,

    b.employment_length,

    b.application_type,

    b.verification_status,

    s.loan_status,

    s.outcome_category,

    f.loan_amount,

    f.funded_amount,

    f.annual_income,

    f.interest_rate,

    f.installment,

    f.term_months,

    f.fico_midpoint,

    f.credit_history_years,

    f.dti,

    f.loan_to_income,

    f.installment_to_income,

    f.revolving_utilization,

    f.total_payment,

    f.principal_received,

    f.interest_received,

    f.late_fees_received,

    f.recoveries,

    f.collection_recovery_fee,

    f.outstanding_principal,

    f.default_flag,

    f.is_resolved,

    f.dti_anomaly_flag,

    f.income_anomaly_flag

FROM core.fact_loans f

JOIN core.dim_date d
    ON f.issue_date_key = d.date_key

LEFT JOIN core.dim_credit_grade g
    ON f.grade_key = g.grade_key

LEFT JOIN core.dim_purpose p
    ON f.purpose_key = p.purpose_key

LEFT JOIN core.dim_geography geo
    ON f.geography_key = geo.geography_key

LEFT JOIN core.dim_borrower_profile b
    ON f.borrower_profile_key = b.borrower_profile_key

JOIN core.dim_loan_status s
    ON f.status_key = s.status_key;

COMMIT;

