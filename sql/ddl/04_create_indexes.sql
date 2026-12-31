CREATE INDEX IF NOT EXISTS idx_loans_issue_date
ON core.fact_loans(issue_date_key);

CREATE INDEX IF NOT EXISTS idx_loans_grade
ON core.fact_loans(grade_key);

CREATE INDEX IF NOT EXISTS idx_loans_purpose
ON core.fact_loans(purpose_key);

CREATE INDEX IF NOT EXISTS idx_loans_geography
ON core.fact_loans(geography_key);

CREATE INDEX IF NOT EXISTS idx_loans_status
ON core.fact_loans(status_key);

CREATE INDEX IF NOT EXISTS idx_loans_borrower_profile
ON core.fact_loans(borrower_profile_key);

CREATE INDEX IF NOT EXISTS idx_loans_default
ON core.fact_loans(default_flag)
WHERE is_resolved = TRUE;

CREATE INDEX IF NOT EXISTS idx_loans_vintage_grade
ON core.fact_loans(issue_date_key, grade_key);

CREATE INDEX IF NOT EXISTS idx_risk_scores_loan
ON risk.fact_risk_scores(loan_id);

CREATE INDEX IF NOT EXISTS idx_risk_scores_pd
ON risk.fact_risk_scores(probability_of_default);

CREATE INDEX IF NOT EXISTS idx_macro_series_date
ON macro.fact_macro_indicators(series_id, observation_date);
