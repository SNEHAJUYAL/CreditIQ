INSERT INTO core.dim_date (
    date_key,
    full_date,
    year,
    quarter,
    month,
    month_name,
    year_month,
    year_quarter,
    day_of_week,
    is_weekend
)
SELECT
    TO_CHAR(d, 'YYYYMMDD')::INTEGER,
    d::DATE,
    EXTRACT(YEAR FROM d)::SMALLINT,
    EXTRACT(QUARTER FROM d)::SMALLINT,
    EXTRACT(MONTH FROM d)::SMALLINT,
    TRIM(TO_CHAR(d, 'Month')),
    TO_CHAR(d, 'YYYY-MM'),
    TO_CHAR(d, 'YYYY') || '-Q' ||
        EXTRACT(QUARTER FROM d)::INTEGER,
    EXTRACT(ISODOW FROM d)::SMALLINT,
    EXTRACT(ISODOW FROM d) IN (6, 7)
FROM generate_series(
    DATE '2007-01-01',
    DATE '2035-12-31',
    INTERVAL '1 day'
) AS g(d)
ON CONFLICT (date_key) DO NOTHING;
