import logging
from pathlib import Path

import pandas as pd
import yaml

from src.config import PROJECT_ROOT, load_config


# ==========================================
# 1. LOGGING CONFIGURATION
# ==========================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


# ==========================================
# 2. LOAD DATA QUALITY RULES
# ==========================================

def load_rules() -> list[dict]:
    """Load and validate data quality rules from YAML."""

    rules_path = (
        PROJECT_ROOT
        / "config"
        / "data_quality_rules.yaml"
    )

    if not rules_path.is_file():
        raise FileNotFoundError(
            f"Rules file not found: {rules_path}"
        )

    with rules_path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise ValueError("Invalid YAML configuration")

    rules = config.get("rules")

    if not isinstance(rules, list) or not rules:
        raise ValueError("No valid rules found")

    required_keys = {
        "id",
        "column",
        "type",
        "severity"
    }

    supported_rules = {
        "not_null",
        "unique",
        "greater_than",
        "between",
        "allowed_values",
        "nonnegative_integer",
        "less_than_or_equal_column"
    }

    rule_ids = set()

    for rule in rules:

        if not isinstance(rule, dict):
            raise ValueError("Invalid rule format")

        missing_keys = required_keys - rule.keys()

        if missing_keys:
            raise ValueError(
                f"Missing rule keys: {missing_keys}"
            )

        if rule["id"] in rule_ids:
            raise ValueError(
                f"Duplicate rule ID: {rule['id']}"
            )

        rule_ids.add(rule["id"])

        if rule["severity"] not in {"critical", "warning"}:
            raise ValueError(
                f"Invalid severity: {rule['severity']}"
            )

        if rule["type"] not in supported_rules:
            raise ValueError(
                f"Unsupported rule: {rule['type']}"
            )

        extra_keys = {
            "greater_than": {"value"},
            "between": {"minimum", "maximum"},
            "allowed_values": {"values"},
            "less_than_or_equal_column": {
                "reference_column"
            }
        }

        required_extra = extra_keys.get(
            rule["type"], set()
        )

        missing_extra = required_extra - rule.keys()

        if missing_extra:
            raise ValueError(
                f"Rule {rule['id']} missing: {missing_extra}"
            )

        if rule["type"] == "between":

            if rule["minimum"] > rule["maximum"]:
                raise ValueError(
                    f"Invalid range in {rule['id']}"
                )

            if rule.get("inclusive", "both") not in {
                "both", "neither", "left", "right"
            }:
                raise ValueError(
                    f"Invalid boundary setting in {rule['id']}"
                )

        if rule["type"] == "allowed_values":

            if (
                not isinstance(rule["values"], list)
                or not rule["values"]
            ):
                raise ValueError(
                    f"Invalid allowed values in {rule['id']}"
                )

    logger.info(
        "Loaded %d validation rules",
        len(rules)
    )

    return rules


# ==========================================
# 3. LOAD LENDINGCLUB DATA
# ==========================================

def load_dataset(
    rules: list[dict],
    sample_size: int = 10000
) -> pd.DataFrame:
    """Load required columns from the accepted loan dataset."""

    if sample_size <= 0:
        raise ValueError(
            "Sample size must be positive"
        )

    config = load_config()

    file_path = (
        PROJECT_ROOT
        / config["paths"]["raw_data"]
        / "lendingclub"
        / "accepted_2007_to_2018Q4.csv.gz"
    )

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Dataset not found: {file_path}"
        )

    required_columns = {
        rule["column"]
        for rule in rules
    }

    required_columns.update(
        rule["reference_column"]
        for rule in rules
        if "reference_column" in rule
    )

    logger.info(
        "Loading dataset: %s",
        file_path.name
    )

    df = pd.read_csv(
        file_path,
        usecols=sorted(required_columns),
        compression="infer",
        nrows=sample_size,
        low_memory=False
    )

    if df.empty:
        raise ValueError("Dataset is empty")

    logger.info(
        "Loaded %d rows and %d columns",
        len(df),
        len(df.columns)
    )

    return df


# ==========================================
# 4. EXECUTE A SINGLE VALIDATION RULE
# ==========================================

def validate_rule(
    df: pd.DataFrame,
    rule: dict
) -> dict:
    """Execute one data quality rule."""

    if df.empty:
        raise ValueError(
            "Cannot validate an empty dataset"
        )

    column = rule["column"]
    rule_type = rule["type"]

    if column not in df.columns:
        raise KeyError(
            f"Missing column: {column}"
        )

    series = df[column]

    # --------------------------------------
    # Rule 1: Missing values
    # --------------------------------------

    if rule_type == "not_null":

        valid = (
            series.notna()
            & series.astype("string")
            .str.strip()
            .ne("")
        )

    # --------------------------------------
    # Rule 2: Duplicate values
    # --------------------------------------

    elif rule_type == "unique":

        valid = (
            series.notna()
            & ~series.duplicated(keep=False)
        )

    # --------------------------------------
    # Rule 3: Greater than threshold
    # --------------------------------------

    elif rule_type == "greater_than":

        numeric = pd.to_numeric(
            series,
            errors="coerce"
        )

        valid = (
            numeric.gt(rule["value"])
            & numeric.lt(float("inf"))
        )

    # --------------------------------------
    # Rule 4: Numerical range
    # --------------------------------------

    elif rule_type == "between":

        numeric = pd.to_numeric(
            series,
            errors="coerce"
        )

        valid = numeric.between(
            rule["minimum"],
            rule["maximum"],
            inclusive=rule.get(
                "inclusive", "both"
            )
        )

    # --------------------------------------
    # Rule 5: Allowed categorical values
    # --------------------------------------

    elif rule_type == "allowed_values":

        if rule.get("strip", False):

            series = (
                series.astype("string")
                .str.strip()
            )

        valid = series.isin(
            rule["values"]
        )

    # --------------------------------------
    # Rule 6: Non-negative integers
    # --------------------------------------

    elif rule_type == "nonnegative_integer":

        numeric = pd.to_numeric(
            series,
            errors="coerce"
        )

        valid = (
            (numeric >= 0)
            & (numeric % 1 == 0)
        )

    # --------------------------------------
    # Rule 7: Cross-column validation
    # --------------------------------------

    elif rule_type == "less_than_or_equal_column":

        reference = rule["reference_column"]

        if reference not in df.columns:

            raise KeyError(
                f"Missing reference column: {reference}"
            )

        left = pd.to_numeric(
            series,
            errors="coerce"
        )

        right = pd.to_numeric(
            df[reference],
            errors="coerce"
        )

        valid = (
            (left <= right)
            & (left.abs() < float("inf"))
            & (right.abs() < float("inf"))
        )

    else:

        raise ValueError(
            f"Unsupported rule type: {rule_type}"
        )

    # --------------------------------------
    # Calculate validation metrics
    # --------------------------------------

    valid = valid.fillna(False)

    total_rows = len(df)

    failed_count = int(
        (~valid).sum()
    )

    passed_count = (
        total_rows - failed_count
    )

    pass_rate = round(
        passed_count / total_rows * 100,
        2
    )

    failure_rate = round(
        failed_count / total_rows * 100,
        2
    )

    status = (
        "PASS"
        if failed_count == 0
        else "FAIL"
    )

    return {
        "rule_id": rule["id"],
        "column": column,
        "rule_type": rule_type,
        "severity": rule["severity"],
        "description": rule.get("description", ""),
        "total_rows": total_rows,
        "passed_rows": passed_count,
        "failed_rows": failed_count,
        "pass_rate": pass_rate,
        "failure_rate": failure_rate,
        "status": status
    }


# ==========================================
# 5. EXECUTE ALL VALIDATION RULES
# ==========================================

def validate_dataset(
    df: pd.DataFrame,
    rules: list[dict]
) -> pd.DataFrame:
    """Run all configured data quality rules."""

    if df.empty:
        raise ValueError("Dataset is empty")

    if not rules:
        raise ValueError("No validation rules supplied")

    results = []

    for rule in rules:

        logger.info(
            "Executing rule %s on column %s",
            rule["id"],
            rule["column"]
        )

        result = validate_rule(
            df,
            rule
        )

        results.append(result)

    report = pd.DataFrame(results)

    logger.info(
        "Completed %d validation rules",
        len(report)
    )

    return report


# ==========================================
# 6. GENERATE VALIDATION SUMMARY
# ==========================================

def generate_summary(
    report: pd.DataFrame
) -> dict:
    """Generate an overall data quality summary."""

    if report.empty:
        raise ValueError("Validation report is empty")

    passed = report["status"].eq("PASS")

    failed = report["status"].eq("FAIL")

    critical_failures = int(
        (
            failed
            & report["severity"].eq("critical")
        ).sum()
    )

    warnings = int(
        (
            failed
            & report["severity"].eq("warning")
        ).sum()
    )

    total_rules = len(report)

    passed_rules = int(passed.sum())

    failed_rules = int(failed.sum())

    rule_pass_rate = round(
        passed_rules / total_rules * 100,
        2
    )

    total_checks = int(
        report["total_rows"].sum()
    )

    passed_checks = int(
        report["passed_rows"].sum()
    )

    failed_checks = int(
        report["failed_rows"].sum()
    )

    check_pass_rate = round(
        passed_checks / total_checks * 100,
        4
    )

    if critical_failures > 0:

        pipeline_status = "BLOCKED"

    elif warnings > 0:

        pipeline_status = "REVIEW REQUIRED"

    else:

        pipeline_status = "PASSED"

    return {
        "records_inspected": int(
            report["total_rows"].iloc[0]
        ),
        "total_rules": total_rules,
        "passed_rules": passed_rules,
        "failed_rules": failed_rules,
        "critical_failures": critical_failures,
        "warnings": warnings,
        "rule_pass_rate_percent": rule_pass_rate,
        "total_checks": total_checks,
        "passed_checks": passed_checks,
        "failed_checks": failed_checks,
        "check_pass_rate_percent": check_pass_rate,
        "pipeline_status": pipeline_status
    }


# ==========================================
# 7. SAVE DATA QUALITY REPORTS
# ==========================================

def save_report(
    report: pd.DataFrame,
    summary: dict
) -> None:
    """Export data quality reports."""

    import json

    config = load_config()

    output_path = (
        PROJECT_ROOT
        / config["paths"]["outputs"]
    )

    output_path.mkdir(
        parents=True,
        exist_ok=True
    )

    csv_path = (
        output_path
        / "data_quality_report.csv"
    )

    json_path = (
        output_path
        / "data_quality_report.json"
    )

    summary_path = (
        output_path
        / "data_quality_summary.json"
    )

    report.to_csv(
        csv_path,
        index=False
    )

    report.to_json(
        json_path,
        orient="records",
        indent=4
    )

    with summary_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            indent=4
        )

    logger.info(
        "CSV report saved: %s",
        csv_path
    )

    logger.info(
        "JSON report saved: %s",
        json_path
    )

    logger.info(
        "Summary saved: %s",
        summary_path
    )


# ==========================================
# 8. MAIN EXECUTION PIPELINE
# ==========================================

def main() -> None:
    """Execute the CreditIQ data quality pipeline."""

    logger.info(
        "Starting CreditIQ data quality pipeline"
    )

    # Load YAML rules
    rules = load_rules()

    # Load sample dataset
    df = load_dataset(
        rules,
        sample_size=10000
    )

    # Execute validation
    report = validate_dataset(
        df,
        rules
    )

    # Generate summary
    summary = generate_summary(report)

    # Save reports
    save_report(report, summary)

    # Display detailed report
    print("\n" + "=" * 80)
    print("CREDITIQ DATA QUALITY REPORT")
    print("=" * 80)

    display_columns = [
        "rule_id",
        "column",
        "severity",
        "total_rows",
        "passed_rows",
        "failed_rows",
        "pass_rate",
        "status"
    ]

    print(
        report[display_columns]
        .to_string(index=False)
    )

    # Display summary
    print("\n" + "=" * 80)
    print("VALIDATION SUMMARY")
    print("=" * 80)

    for key, value in summary.items():

        label = (
            key.replace("_", " ")
            .title()
        )

        print(f"{label}: {value}")

    # Identify failed rules
    failed_rules = report[
        report["status"] == "FAIL"
    ]

    if not failed_rules.empty:

        print("\n" + "=" * 80)
        print("FAILED QUALITY RULES")
        print("=" * 80)

        print(
            failed_rules[[
                "rule_id",
                "column",
                "severity",
                "failed_rows",
                "description"
            ]].to_string(index=False)
        )

    # Determine pipeline status
    if summary["critical_failures"] > 0:

        logger.error(
            "Pipeline blocked due to critical failures"
        )

        raise SystemExit(1)

    elif summary["warnings"] > 0:

        logger.warning(
            "Pipeline completed with warnings"
        )

    else:

        logger.info(
            "All validation rules passed"
        )


# ==========================================
# 9. PROGRAM ENTRY POINT
# ==========================================

if __name__ == "__main__":
    main()