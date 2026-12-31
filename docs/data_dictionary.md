# CreditIQ — Data Dictionary

## 1. Document Information

- Version: 1.0
- Project: CreditIQ
- Data source: LendingClub
- Dataset: accepted_2007_to_2018Q4.csv.gz
- Profiling method: First 10,000 records
- Currency: USD
- Status: In progress

## 2. Dataset Overview

The accepted loan dataset contains 151 columns covering
loan characteristics, borrower information, credit history,
repayment performance and financial outcomes.

The initial profiling sample contains 10,000 observations.

All statistics are preliminary and require full-dataset
validation.

## 3. Loan Identification and Financial Characteristics

| Column | Business Definition | Expected Type | Unit |
|---|---|---|---|
| id | Unique loan identifier | String | Identifier |
| member_id | Borrower identifier | String | Identifier |
| loan_amnt | Listed loan amount | Decimal | USD |
| funded_amnt | Total amount committed to the loan | Decimal | USD |
| funded_amnt_inv | Amount committed by investors | Decimal | USD |
| term | Scheduled repayment duration | Integer | Months |
| int_rate | Annual loan interest rate | Decimal | Percentage |
| installment | Scheduled monthly repayment | Decimal | USD |
| grade | Lender-assigned credit grade | String | Category |
| sub_grade | Detailed lender credit classification | String | Category |

## 4. Preliminary Data Quality Rules

| Column | Validation Rule | Severity |
|---|---|---|
| id | Must be populated and unique for valid loan records | Critical |
| member_id | Monitor availability | Warning |
| loan_amnt | Must be greater than zero | Critical |
| funded_amnt | Must be positive for funded loans | Critical |
| funded_amnt_inv | Must be non-negative | Critical |
| term | Must normalise to 36 or 60 months | Critical |
| int_rate | Must be positive and below 100 percentage points | Critical |
| installment | Must be positive | Critical |
| grade | Must belong to grades A through G | Critical |
| sub_grade | Must match its parent grade and level 1–5 | Critical |

## 5. Preliminary Findings

- All 10,000 sampled loan IDs are unique.
- Member ID is missing in 100% of sampled records.
- 70.52% of sampled loans have a 36-month tenure.
- 29.48% have a 60-month tenure.
- Grades B and C represent 58.73% of sampled loans.
- Average loan amount is approximately USD 15,104.44.
- Median loan amount is USD 14,000.
- Average annual interest rate is 12.30%.
- No differences were observed between listed and
  funded amounts in the sample.

## 6. Modelling Considerations

Loan and borrower identifiers must be excluded from
predictive features.

Funding, pricing, grading and repayment variables require
availability checks against the intended prediction time.

Post-origination information must be excluded from
origination-time prediction models.

## 7. Limitations

The profiling sample is not a random or complete sample
of the historical loan portfolio.

Validation thresholds are provisional project rules.

Full-dataset analysis is required before finalising
business conclusions or transformation decisions.