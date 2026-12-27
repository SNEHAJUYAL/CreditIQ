# CreditIQ — Project Charter

**Project:** Credit Risk, Portfolio Profitability and Lending Decision Intelligence

**Version:** 1.0

**Project Owner:** Sneha Juyal

**Status:** Initiation and development

## 1. Executive Summary

CreditIQ is an educational, end-to-end analytics platform designed to investigate historical consumer lending performance, credit risk, portfolio profitability and lending policy scenarios.

The platform will integrate data engineering, business intelligence, financial modelling, statistical analysis, machine learning and business decision support.

## 2. Business Problem

Lending institutions must balance portfolio growth, interest income, credit losses, operating costs and risk exposure.

Fragmented data and inconsistent analytical processes can limit their ability to understand historical portfolio performance and evaluate alternative lending strategies.

## 3. Project Objectives

- Develop a reproducible lending data pipeline.
- Establish a validated analytical data warehouse.
- Analyse historical loan performance and credit risk.
- Develop and evaluate default prediction models.
- Estimate portfolio profitability using documented financial assumptions.
- Develop interactive lending policy simulations.
- Create executive and operational business intelligence dashboards.
- Document business requirements, testing and model governance.

## 4. Project Scope

The project will primarily examine historical LendingClub personal loan data, focusing on 36-month loans issued between 2012 and 2015, with final loan outcomes where available.

Macroeconomic data will be incorporated from FRED.

The platform will use Python, SQL, DuckDB, PostgreSQL, Excel, Power BI, Tableau, Streamlit and relevant software engineering tools.

## 5. Scope Exclusions

- Live loan approval or rejection.
- Real-time customer credit scoring.
- Production banking system integration.
- Processing confidential customer information.
- Claims of regulatory certification or production readiness.

## 6. Key Performance Indicators

- Total funded amount
- Loan volume
- Historical default rate
- Credit loss rate
- Recovery rate
- Interest income
- Estimated portfolio contribution
- Probability of default
- Model discrimination and calibration

## 7. Success Criteria

- Reproducible data ingestion and transformation.
- Documented and validated KPI calculations.
- Consistent financial calculations across analytical tools.
- Evaluated predictive models without known target leakage.
- Interactive dashboards and scenario analysis.
- Documented assumptions, limitations and testing.
- A professional, reproducible GitHub portfolio.

## 8. Risks and Limitations

Historical funded loan data is subject to selection bias. Rejected applications do not provide observed repayment outcomes.

Historical relationships may not generalise to current lending markets.

Financial estimates depend on available payment information and documented cost assumptions.

The platform is intended for educational and analytical demonstration, not real-world lending decisions.