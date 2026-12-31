"""
CreditIQ — Risk and Finance Database Integration
"""

from pathlib import Path

import numpy as np
import pandas as pd

from src.database.connection import get_engine


ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "outputs" / "finance"

VERSION = "1.0.0"
YEAR = 2014

EXPECTED_LOANS = 162570


RISK_COLUMNS = [
    "loan_id",
    "model_version",
    "evaluation_year",
    "charge_off_probability",
    "raw_probability",
    "risk_decile",
    "lgd_proxy",
    "ead_ratio",
    "estimated_ead",
    "expected_loss",
    "expected_loss_rate",
    "realized_loss_proxy",
    "parameter_source"
]


FINANCE_COLUMNS = [
    "loan_id",
    "model_version",
    "evaluation_year",
    "scenario",
    "gross_revenue",
    "funding_cost",
    "servicing_cost",
    "acquisition_cost",
    "total_operating_cost",
    "pre_loss_contribution",
    "expected_loss_adjusted_contribution",
    "realized_loss_adjusted_contribution",
    "return_on_funded_pct"
]


def normalize_value(value):

    if pd.isna(value):
        return None

    if isinstance(value, np.generic):
        return value.item()

    return value


def prepare_frame(df, columns):

    df = df.rename(
        columns={"id": "loan_id"}
    ).copy()

    if "model_version" in df.columns:

        if not df["model_version"].eq(VERSION).all():
            raise ValueError("Model version mismatch")

    df["model_version"] = VERSION
    df["evaluation_year"] = YEAR

    if len(df) != EXPECTED_LOANS:
        raise ValueError("Unexpected record count")

    if df["loan_id"].duplicated().any():
        raise ValueError("Duplicate loan IDs")

    if df[columns].isna().any().any():
        raise ValueError("Missing required values")

    return df[columns]


def bulk_upsert(
    cursor,
    frame,
    table,
    columns,
    keys,
    temporary
):

    column_list = ", ".join(columns)

    cursor.execute(
        f"""
        CREATE TEMP TABLE {temporary}
        ON COMMIT DROP
        AS SELECT {column_list}
        FROM {table}
        WITH NO DATA
        """
    )

    with cursor.copy(
        f"COPY {temporary} ({column_list}) FROM STDIN"
    ) as copy:

        for row in frame.itertuples(
            index=False,
            name=None
        ):

            copy.write_row(
                tuple(
                    normalize_value(value)
                    for value in row
                )
            )

    updates = ", ".join(
        f"{column} = EXCLUDED.{column}"
        for column in columns
        if column not in keys
    )

    cursor.execute(
        f"""
        INSERT INTO {table} ({column_list})
        SELECT {column_list}
        FROM {temporary}
        WHERE TRUE

        ON CONFLICT ({", ".join(keys)})

        DO UPDATE SET
            {updates},
            loaded_at = CURRENT_TIMESTAMP
        """
    )


def main():

    risk = pd.read_parquet(
        DATA / "loan_expected_loss.parquet"
    )

    risk = prepare_frame(
        risk, RISK_COLUMNS
    )

    reference_ids = set(risk["loan_id"])

    engine = get_engine()
    connection = engine.raw_connection()

    try:

        with connection.cursor() as cursor:

            print("Loading risk scores...")

            bulk_upsert(
                cursor,
                risk,
                "risk.model_evaluation_scores",
                RISK_COLUMNS,
                [
                    "loan_id",
                    "model_version",
                    "evaluation_year"
                ],
                "temp_risk_scores"
            )

            for scenario in [
                "optimistic",
                "baseline",
                "adverse"
            ]:

                print(f"Loading {scenario} scenario...")

                df = pd.read_parquet(
                    DATA / f"profitability_{scenario}.parquet"
                )

                df = prepare_frame(
                    df, FINANCE_COLUMNS
                )

                if not df["scenario"].eq(scenario).all():
                    raise ValueError("Scenario mismatch")

                if set(df["loan_id"]) != reference_ids:
                    raise ValueError("Loan population mismatch")

                bulk_upsert(
                    cursor,
                    df,
                    "finance.scenario_results",
                    FINANCE_COLUMNS,
                    [
                        "loan_id",
                        "model_version",
                        "evaluation_year",
                        "scenario"
                    ],
                    f"temp_finance_{scenario}"
                )

            cursor.execute("""
                SELECT COUNT(*)
                FROM risk.model_evaluation_scores
                WHERE model_version = %s
                AND evaluation_year = %s
            """, (VERSION, YEAR))

            risk_count = cursor.fetchone()[0]

            cursor.execute("""
                SELECT scenario, COUNT(*)
                FROM finance.scenario_results
                WHERE model_version = %s
                AND evaluation_year = %s
                GROUP BY scenario
            """, (VERSION, YEAR))

            scenario_counts = dict(cursor.fetchall())

            if risk_count != EXPECTED_LOANS:
                raise ValueError("Risk count mismatch")

            expected_counts = {
                name: EXPECTED_LOANS
                for name in [
                    "optimistic",
                    "baseline",
                    "adverse"
                ]
            }

            if scenario_counts != expected_counts:
                raise ValueError("Finance count mismatch")

        connection.commit()

        print("\nDATABASE INTEGRATION SUCCESSFUL")

        print("Risk records:", risk_count)

        print("Scenario counts:", scenario_counts)

        print(
            "Total finance records:",
            sum(scenario_counts.values())
        )

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()
        engine.dispose()


if __name__ == "__main__":
    main()
