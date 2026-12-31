"""
CreditIQ — Automated Business Analytics Export
"""

from pathlib import Path
import json

import pandas as pd
from sqlalchemy import text

from src.database.connection import get_engine


ROOT = Path(__file__).resolve().parents[2]

OUTPUT = ROOT / "outputs" / "sql"

OUTPUT.mkdir(parents=True, exist_ok=True)


VIEWS = {
    "01_executive_kpis": (
        "vw_executive_kpis", ""
    ),
    "02_yearly_vintage": (
        "vw_yearly_vintage", "issue_year"
    ),
    "03_grade_risk": (
        "vw_grade_risk", "grade"
    ),
    "04_state_performance": (
        "vw_state_performance", "volume_rank"
    ),
    "05_purpose_performance": (
        "vw_purpose_performance", "originations DESC"
    ),
    "06_borrower_segments": (
        "vw_borrower_segments", "total_loans DESC"
    ),
    "07_monthly_trends": (
        "vw_monthly_trends", "issue_month"
    ),
    "08_term_analysis": (
        "vw_term_analysis", "term_months"
    ),
    "09_risk_pareto": (
        "vw_risk_pareto",
        "charged_off_original_amount DESC, purpose"
    ),
    "10_recovery_analysis": (
        "vw_recovery_analysis", "grade"
    ),
    "11_data_quality": (
        "vw_data_quality", ""
    )
}


def main():

    engine = get_engine()

    summary = {}

    try:

        with engine.connect() as conn:

            for filename, (view, order) in VIEWS.items():

                query = f"SELECT * FROM analytics.{view}"

                if order:
                    query += f" ORDER BY {order}"

                df = pd.read_sql(
                    text(query),
                    conn,
                    coerce_float=False
                )

                if df.empty:
                    raise ValueError(
                        f"Empty analytical view: {view}"
                    )

                df.to_csv(
                    OUTPUT / f"{filename}.csv",
                    index=False
                )

                summary[filename] = {
                    "rows": len(df),
                    "columns": len(df.columns),
                    "status": "EXPORTED"
                }

                print(
                    f"{filename:35} "
                    f"{len(df):>8,} rows"
                )

        with (
            OUTPUT / "analytics_export_summary.json"
        ).open("w", encoding="utf-8") as file:

            json.dump(summary, file, indent=4)

        print("\nAll analytical reports exported.")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
