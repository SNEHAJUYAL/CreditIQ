
WITH grade_analysis AS (

    SELECT

        g.grade,

        COUNT(*) AS total_loans,

        SUM(f.loan_amount) AS total_originations,

        COUNT(*) FILTER (
            WHERE f.is_resolved
        ) AS resolved_loans,

        COUNT(*) FILTER (
            WHERE f.default_flag = 1
        ) AS charged_off_loans,

        ROUND(
            AVG(f.default_flag::NUMERIC) * 100,
            4
        ) AS charge_off_rate_pct,

        ROUND(
            AVG(f.interest_rate),
            2
        ) AS avg_interest_rate_pct,

        ROUND(
            AVG(f.fico_midpoint),
            2
        ) AS avg_fico,

        ROUND(
            AVG(f.dti),
            2
        ) AS avg_dti,

        ROUND(
            AVG(f.loan_amount),
            2
        ) AS avg_loan_amount

    FROM core.fact_loans f

    LEFT JOIN core.dim_credit_grade g
        ON f.grade_key = g.grade_key

    GROUP BY g.grade
)

SELECT

    *,

    ROUND(
        total_originations * 100.0
        / SUM(total_originations) OVER (),
        2
    ) AS portfolio_share_pct,

    ROUND(
        charged_off_loans * 100.0
        / NULLIF(
            SUM(charged_off_loans) OVER (), 0
        ),
        2
    ) AS charge_off_contribution_pct,

    DENSE_RANK() OVER (
        ORDER BY charge_off_rate_pct DESC NULLS LAST
    ) AS risk_rank

FROM grade_analysis

ORDER BY grade;

