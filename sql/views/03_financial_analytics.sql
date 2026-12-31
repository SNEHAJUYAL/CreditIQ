
BEGIN;

CREATE OR REPLACE VIEW analytics.vw_expected_loss_summary AS

SELECT

    r.model_version,

    r.evaluation_year,

    COUNT(*) AS total_loans,

    SUM(f.funded_amount) AS total_funded,

    ROUND(
        AVG(r.charge_off_probability)*100,4
    ) AS average_charge_off_probability_pct,

    ROUND(
        AVG(r.lgd_proxy)*100,4
    ) AS mean_lgd_proxy_pct,

    SUM(r.estimated_ead) AS total_estimated_ead,

    SUM(r.expected_loss) AS expected_credit_loss,

    SUM(r.realized_loss_proxy) AS realized_loss_proxy,

    SUM(r.expected_loss)
        - SUM(r.realized_loss_proxy)
        AS loss_estimation_error,

    ROUND(
        100.0 * SUM(r.expected_loss)
        / NULLIF(SUM(f.funded_amount),0),
        4
    ) AS expected_loss_rate_pct,

    ROUND(
        100.0 * SUM(r.realized_loss_proxy)
        / NULLIF(SUM(f.funded_amount),0),
        4
    ) AS realized_loss_rate_pct

FROM risk.model_evaluation_scores r

JOIN core.fact_loans f
    ON r.loan_id = f.loan_id

GROUP BY r.model_version, r.evaluation_year;


CREATE OR REPLACE VIEW analytics.vw_financial_scenarios AS

SELECT

    p.model_version,

    p.evaluation_year,

    p.scenario,

    COUNT(*) AS total_loans,

    SUM(f.funded_amount) AS total_funded,

    SUM(p.gross_revenue) AS gross_revenue,

    SUM(p.funding_cost) AS funding_cost,

    SUM(p.servicing_cost) AS servicing_cost,

    SUM(p.acquisition_cost) AS acquisition_cost,

    SUM(p.total_operating_cost) AS operating_cost,

    SUM(r.expected_loss) AS expected_loss,

    SUM(r.realized_loss_proxy) AS realized_loss_proxy,

    SUM(
        p.expected_loss_adjusted_contribution
    ) AS expected_loss_adjusted_contribution,

    SUM(
        p.realized_loss_adjusted_contribution
    ) AS realized_loss_adjusted_contribution,

    ROUND(
        100.0 * SUM(
            p.realized_loss_adjusted_contribution
        )
        / NULLIF(SUM(f.funded_amount),0),4
    ) AS return_on_funded_pct

FROM finance.scenario_results p

JOIN core.fact_loans f
    ON p.loan_id = f.loan_id

JOIN risk.model_evaluation_scores r
    ON p.loan_id = r.loan_id
    AND p.model_version = r.model_version
    AND p.evaluation_year = r.evaluation_year

GROUP BY
    p.model_version,
    p.evaluation_year,
    p.scenario;


CREATE OR REPLACE VIEW analytics.vw_risk_decile_finance AS

SELECT

    r.model_version,

    r.evaluation_year,

    r.risk_decile,

    COUNT(*) AS total_loans,

    SUM(f.funded_amount) AS funded_amount,

    ROUND(
        AVG(r.charge_off_probability)*100,4
    ) AS predicted_charge_off_pct,

    ROUND(
        AVG(f.default_flag::NUMERIC)*100,4
    ) AS observed_charge_off_pct,

    SUM(r.expected_loss) AS expected_loss,

    SUM(r.realized_loss_proxy) AS realized_loss_proxy,

    SUM(
        p.realized_loss_adjusted_contribution
    ) AS baseline_contribution,

    ROUND(
        100.0 * SUM(
            p.realized_loss_adjusted_contribution
        )
        / NULLIF(SUM(f.funded_amount),0),4
    ) AS baseline_return_pct

FROM risk.model_evaluation_scores r

JOIN core.fact_loans f
    ON r.loan_id = f.loan_id

JOIN finance.scenario_results p
    ON r.loan_id = p.loan_id
    AND r.model_version = p.model_version
    AND r.evaluation_year = p.evaluation_year

WHERE p.scenario = 'baseline'

GROUP BY
    r.model_version,
    r.evaluation_year,
    r.risk_decile;

COMMIT;

