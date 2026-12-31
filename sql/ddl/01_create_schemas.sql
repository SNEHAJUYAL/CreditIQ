BEGIN;

CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS risk;
CREATE SCHEMA IF NOT EXISTS finance;
CREATE SCHEMA IF NOT EXISTS macro;
CREATE SCHEMA IF NOT EXISTS analytics;

COMMENT ON SCHEMA staging IS
'CreditIQ data ingestion and ETL staging';

COMMENT ON SCHEMA core IS
'Dimensional lending portfolio data warehouse';

COMMENT ON SCHEMA risk IS
'Credit risk modelling and expected loss';

COMMENT ON SCHEMA finance IS
'Loan profitability and financial performance';

COMMENT ON SCHEMA macro IS
'Macroeconomic indicators and stress testing';

COMMENT ON SCHEMA analytics IS
'Business intelligence and reporting views';

COMMIT;
