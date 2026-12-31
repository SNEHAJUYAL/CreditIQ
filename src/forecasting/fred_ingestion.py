from pathlib import Path
from io import StringIO

import pandas as pd
import requests

OUTPUT = Path("data/external/fred")
OUTPUT.mkdir(parents=True, exist_ok=True)

SERIES = {
    "UNRATE": "unemployment_rate",
    "FEDFUNDS": "federal_funds_rate",
    "CPIAUCSL": "consumer_price_index",
}

frames = []

print("=" * 65)
print("CREDITIQ | MACROECONOMIC DATA INGESTION")
print("=" * 65)

for series_id, name in SERIES.items():

    print(f"\nDownloading {series_id}...")

    response = requests.get(
        "https://fred.stlouisfed.org/graph/fredgraph.csv",
        params={
            "id": series_id,
            "cosd": "1999-01-01",
        },
        timeout=60,
    )

    response.raise_for_status()

    df = pd.read_csv(StringIO(response.text))

    if series_id not in df.columns:
        raise ValueError(f"Invalid response for {series_id}")

    df = df.iloc[:, :2].copy()
    df.columns = ["date", name]

    df["date"] = pd.to_datetime(df["date"])
    df[name] = pd.to_numeric(df[name], errors="coerce")

    df = df.sort_values("date")

    assert not df.empty
    assert not df["date"].duplicated().any()
    assert df[name].notna().any()

    df.to_csv(OUTPUT / f"{series_id}.csv", index=False)

    frames.append(df.set_index("date"))

    print(f"Rows downloaded: {len(df):,}")
    print(f"Missing values: {df[name].isna().sum()}")

macro = pd.concat(frames, axis=1).sort_index()

macro = macro.asfreq("MS")

macro["inflation_yoy"] = (
    macro["consumer_price_index"]
    .pct_change(12, fill_method=None) * 100
)

macro["unemployment_change_12m"] = (
    macro["unemployment_rate"].diff(12)
)

macro["interest_rate_change_12m"] = (
    macro["federal_funds_rate"].diff(12)
)

macro = macro.loc["2000-01-01":].copy()

macro.to_csv(OUTPUT / "macroeconomic_monthly.csv")

macro.to_parquet(OUTPUT / "macroeconomic_monthly.parquet")

print("\n" + "=" * 65)
print("MACROECONOMIC DATA REPORT")
print("=" * 65)

print("Total rows:", len(macro))
print("Total features:", len(macro.columns))
print("Start date:", macro.index.min())
print("End date:", macro.index.max())

print("\nMISSING VALUES")
print(macro.isna().sum())

print("\nDESCRIPTIVE STATISTICS")
print(macro.describe().round(3).T)

print("\nLATEST 5 MONTHS")
print(macro.tail().round(3).to_string())

print("\nMACROECONOMIC INGESTION COMPLETED")
