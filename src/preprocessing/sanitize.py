"""
CreditIQ — Raw Dataset Sanitation v3
"""

import pandas as pd


def sanitize_batch(df):

    ids = df["id"].astype("string").str.strip()

    valid = ids.str.fullmatch(
        r"[0-9]+", na=False
    )

    summary = ids.str.fullmatch(
        r"Total amount funded in policy code [12]:\s*[\d,.]+",
        na=False
    )

    heading = ids.eq(
        "Loans that do not meet the credit policy"
    ).fillna(False)

    fields = [
        "loan_status",
        "issue_d",
        "term"
    ]

    excluded = (
        (summary | heading)
        & df[fields].isna().all(axis=1)
    )

    unknown = ~(valid | excluded)

    if unknown.any():
        raise ValueError(
            "Unexpected invalid records:\n"
            + df.loc[
                unknown, ["id", *fields]
            ].head(10).to_string()
        )

    loans = df.loc[valid].copy()

    loans["id"] = ids.loc[valid]

    audit = df.loc[
        excluded,
        ["id", *fields]
    ].copy()

    audit["exclusion_reason"] = (
        heading.loc[excluded].map({
            True: "Credit policy section heading",
            False: "Funding summary"
        })
    )

    return loans, audit
