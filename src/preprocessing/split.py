"""
CreditIQ — Chronological Dataset Splitting
"""

import pandas as pd


def temporal_split(
    df,
    train_end,
    validation_end,
    test_end
):

    dates = pd.to_datetime(
        df["issue_d"], errors="coerce"
    )

    if dates.isna().any():
        raise ValueError("Missing origination dates")

    train_end = pd.Timestamp(train_end)
    validation_end = pd.Timestamp(validation_end)
    test_end = pd.Timestamp(test_end)

    if not train_end < validation_end < test_end:
        raise ValueError("Invalid chronological boundaries")

    train = df.loc[
        dates.lt(train_end)
    ].copy()

    validation = df.loc[
        dates.ge(train_end)
        & dates.lt(validation_end)
    ].copy()

    test = df.loc[
        dates.ge(validation_end)
        & dates.lt(test_end)
    ].copy()

    excluded = df.loc[
        dates.ge(test_end)
    ].copy()

    for name, frame in [
        ("train", train),
        ("validation", validation),
        ("test", test)
    ]:

        if frame.empty:
            raise ValueError(f"{name} split is empty")

        if frame["default_flag"].nunique() != 2:
            raise ValueError(
                f"{name} must contain both target classes"
            )

    assert train["issue_d"].max() < validation["issue_d"].min()
    assert validation["issue_d"].max() < test["issue_d"].min()

    return train, validation, test, excluded
