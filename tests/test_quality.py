import pandas as pd
import pytest

from src.validation.quality import (
    load_rules,
    validate_rule,
    validate_dataset,
    generate_summary
)


# ==========================================
# 1. TEST YAML RULE LOADING
# ==========================================

def test_load_rules():

    rules = load_rules()

    assert isinstance(rules, list)
    assert len(rules) == 15


# ==========================================
# 2. TEST UNIQUE RULE IDS
# ==========================================

def test_unique_rule_ids():

    rules = load_rules()

    ids = [rule["id"] for rule in rules]

    assert len(ids) == len(set(ids))


# ==========================================
# 3. TEST MISSING VALUES
# ==========================================

def test_not_null():

    df = pd.DataFrame({
        "id": [101, 102, None, 104]
    })

    rule = {
        "id": "TEST001",
        "column": "id",
        "type": "not_null",
        "severity": "critical"
    }

    result = validate_rule(df, rule)

    assert result["failed_rows"] == 1
    assert result["passed_rows"] == 3
    assert result["status"] == "FAIL"


# ==========================================
# 4. TEST DUPLICATE IDENTIFIERS
# ==========================================

def test_duplicate_ids():

    df = pd.DataFrame({
        "id": [101, 102, 103, 101]
    })

    rule = {
        "id": "TEST002",
        "column": "id",
        "type": "unique",
        "severity": "critical"
    }

    result = validate_rule(df, rule)

    assert result["failed_rows"] == 2


# ==========================================
# 5. TEST POSITIVE LOAN AMOUNTS
# ==========================================

def test_positive_loan_amount():

    df = pd.DataFrame({
        "loan_amnt": [1000, 2000, -500, 0]
    })

    rule = {
        "id": "TEST003",
        "column": "loan_amnt",
        "type": "greater_than",
        "value": 0,
        "severity": "critical"
    }

    result = validate_rule(df, rule)

    assert result["failed_rows"] == 2
    assert result["pass_rate"] == 50.0


# ==========================================
# 6. TEST INTEREST RATE BOUNDARIES
# ==========================================

def test_interest_rate():

    df = pd.DataFrame({
        "int_rate": [10, 15, 0, 100, 150]
    })

    rule = {
        "id": "TEST004",
        "column": "int_rate",
        "type": "between",
        "minimum": 0,
        "maximum": 100,
        "inclusive": "neither",
        "severity": "critical"
    }

    result = validate_rule(df, rule)

    assert result["passed_rows"] == 2
    assert result["failed_rows"] == 3


# ==========================================
# 7. TEST CREDIT GRADES
# ==========================================

def test_credit_grades():

    df = pd.DataFrame({
        "grade": ["A", "B", "C", "Z"]
    })

    rule = {
        "id": "TEST005",
        "column": "grade",
        "type": "allowed_values",
        "values": ["A", "B", "C", "D", "E", "F", "G"],
        "severity": "critical"
    }

    result = validate_rule(df, rule)

    assert result["failed_rows"] == 1


# ==========================================
# 8. TEST LOAN TERM WHITESPACE
# ==========================================

def test_loan_term():

    df = pd.DataFrame({
        "term": [
            " 36 months",
            "60 months",
            "24 months"
        ]
    })

    rule = {
        "id": "TEST006",
        "column": "term",
        "type": "allowed_values",
        "values": ["36 months", "60 months"],
        "strip": True,
        "severity": "critical"
    }

    result = validate_rule(df, rule)

    assert result["failed_rows"] == 1


# ==========================================
# 9. TEST DTI ANOMALY
# ==========================================

def test_dti_anomaly():

    df = pd.DataFrame({
        "dti": [0, 20, 35, 100, 999]
    })

    rule = {
        "id": "DQ010",
        "column": "dti",
        "type": "between",
        "minimum": 0,
        "maximum": 100,
        "inclusive": "both",
        "severity": "warning"
    }

    result = validate_rule(df, rule)

    assert result["failed_rows"] == 1
    assert result["severity"] == "warning"
    assert result["pass_rate"] == 80.0


# ==========================================
# 10. TEST INTEGER VALIDATION
# ==========================================

def test_nonnegative_integer():

    df = pd.DataFrame({
        "delinq_2yrs": [0, 1, 2, -1, 1.5]
    })

    rule = {
        "id": "TEST008",
        "column": "delinq_2yrs",
        "type": "nonnegative_integer",
        "severity": "critical"
    }

    result = validate_rule(df, rule)

    assert result["failed_rows"] == 2


# ==========================================
# 11. TEST FICO RANGE
# ==========================================

def test_fico_range():

    df = pd.DataFrame({
        "fico_range_low": [660, 700, 750],
        "fico_range_high": [664, 704, 740]
    })

    rule = {
        "id": "TEST009",
        "column": "fico_range_low",
        "type": "less_than_or_equal_column",
        "reference_column": "fico_range_high",
        "severity": "critical"
    }

    result = validate_rule(df, rule)

    assert result["failed_rows"] == 1


# ==========================================
# 12. TEST MISSING COLUMN
# ==========================================

def test_missing_column():

    df = pd.DataFrame({
        "income": [1000, 2000]
    })

    rule = {
        "id": "TEST010",
        "column": "loan_amnt",
        "type": "not_null",
        "severity": "critical"
    }

    with pytest.raises(KeyError):
        validate_rule(df, rule)


# ==========================================
# 13. TEST EMPTY DATASET
# ==========================================

def test_empty_dataset():

    df = pd.DataFrame(columns=["id"])

    rule = {
        "id": "TEST011",
        "column": "id",
        "type": "not_null",
        "severity": "critical"
    }

    with pytest.raises(ValueError):
        validate_rule(df, rule)


# ==========================================
# 14. TEST UNSUPPORTED RULE
# ==========================================

def test_unsupported_rule():

    df = pd.DataFrame({
        "id": [1, 2, 3]
    })

    rule = {
        "id": "TEST012",
        "column": "id",
        "type": "unknown_rule",
        "severity": "critical"
    }

    with pytest.raises(ValueError):
        validate_rule(df, rule)


# ==========================================
# 15. TEST MULTIPLE RULES
# ==========================================

def test_validate_dataset():

    df = pd.DataFrame({
        "id": [1, 2, 3],
        "loan_amnt": [1000, 2000, -500]
    })

    rules = [
        {
            "id": "TEST013",
            "column": "id",
            "type": "not_null",
            "severity": "critical"
        },
        {
            "id": "TEST014",
            "column": "loan_amnt",
            "type": "greater_than",
            "value": 0,
            "severity": "critical"
        }
    ]

    report = validate_dataset(df, rules)

    assert len(report) == 2
    assert report["failed_rows"].sum() == 1


# ==========================================
# 16. TEST BLOCKED PIPELINE
# ==========================================

def test_blocked_pipeline():

    report = pd.DataFrame({
        "status": ["PASS", "FAIL"],
        "severity": ["critical", "critical"],
        "total_rows": [100, 100],
        "passed_rows": [100, 99],
        "failed_rows": [0, 1]
    })

    summary = generate_summary(report)

    assert summary["pipeline_status"] == "BLOCKED"
    assert summary["critical_failures"] == 1
    assert summary["total_checks"] == 200


# ==========================================
# 17. TEST WARNING PIPELINE
# ==========================================

def test_warning_pipeline():

    report = pd.DataFrame({
        "status": ["PASS", "FAIL"],
        "severity": ["critical", "warning"],
        "total_rows": [100, 100],
        "passed_rows": [100, 99],
        "failed_rows": [0, 1]
    })

    summary = generate_summary(report)

    assert summary["pipeline_status"] == "REVIEW REQUIRED"
    assert summary["warnings"] == 1
    assert summary["critical_failures"] == 0


# ==========================================
# 18. TEST SUCCESSFUL PIPELINE
# ==========================================

def test_successful_pipeline():

    report = pd.DataFrame({
        "status": ["PASS", "PASS"],
        "severity": ["critical", "warning"],
        "total_rows": [100, 100],
        "passed_rows": [100, 100],
        "failed_rows": [0, 0]
    })

    summary = generate_summary(report)

    assert summary["pipeline_status"] == "PASSED"
    assert summary["rule_pass_rate_percent"] == 100
    assert summary["check_pass_rate_percent"] == 100