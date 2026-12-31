CREATE OR REPLACE VIEW analytics.vw_portfolio_overview AS

SELECT

    COUNT(*) AS total_loans,

    SUM(loan_amount) AS total_originations,

    SUM(funded_amount) AS total_funded_amount,

    ROUND(AVG(loan_amount), 2)
        AS average_loan_amount,

    ROUND(AVG(interest_rate), 2)
        AS average_interest_rate_pct,

    ROUND(AVG(fico_midpoint), 2)
        AS average_fico,

    ROUND(AVG(dti), 2)
        AS average_dti,

    COUNT(*) FILTER (
        WHERE default_flag = 0
    ) AS fully_paid_loans,

    COUNT(*) FILTER (
        WHERE default_flag = 1
    ) AS charged_off_loans,

    COUNT(*) FILTER (
        WHERE NOT is_resolved
    ) AS unresolved_loans,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE default_flag = 1
        )
        / NULLIF(
            COUNT(*) FILTER (
                WHERE is_resolved
            ), 0
        ),
        4
    ) AS resolved_charge_off_rate_pct,

    SUM(interest_received)
        AS total_interest_received,

    SUM(principal_received)
        AS total_principal_received,

    SUM(recoveries)
        AS total_recoveries,

    SUM(outstanding_principal)
        AS total_outstanding_principal,

    SUM(
        CASE
            WHEN default_flag = 1
            THEN loan_amount
            ELSE 0
        END
    ) AS charged_off_original_loan_amount

FROM core.fact_loans;
