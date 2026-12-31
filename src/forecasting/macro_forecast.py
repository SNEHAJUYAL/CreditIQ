from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import SimpleExpSmoothing

OUT = Path("outputs/forecasting")
FIG = OUT / "figures"

FIG.mkdir(parents=True, exist_ok=True)

df = pd.read_parquet(
    "data/external/fred/macroeconomic_monthly.parquet"
).sort_index().asfreq("MS")

features = [
    "unemployment_rate",
    "federal_funds_rate",
    "inflation_yoy",
]

HORIZON = 12

def forecast(series, method, steps):

    if method == "Naive":
        return np.repeat(series.iloc[-1], steps)

    if method == "Exponential Smoothing":
        model = SimpleExpSmoothing(
            series,
            initialization_method="estimated"
        ).fit()

        return np.asarray(model.forecast(steps))

    if method == "ARIMA":
        model = ARIMA(
            series,
            order=(1, 1, 1)
        ).fit()

        if not model.mle_retvals.get("converged", True):
            raise ValueError("ARIMA did not converge")

        return np.asarray(model.forecast(steps))

    raise ValueError(method)


methods = [
    "Naive",
    "Exponential Smoothing",
    "ARIMA",
]

metrics = []

future_dates = pd.date_range(
    df.index[-1] + pd.offsets.MonthBegin(1),
    periods=HORIZON,
    freq="MS",
)

future = pd.DataFrame(index=future_dates)
future.index.name = "date"

print("=" * 70)
print("CREDITIQ | MACROECONOMIC FORECASTING")
print("=" * 70)

for feature in features:

    print(f"\nFORECASTING: {feature}")

    raw = df[feature]

    if pd.isna(raw.iloc[-1]):
        raise ValueError(f"Missing latest value: {feature}")

    results = {}

    for method in methods:

        errors = []
        failed = False

        for offset in [36, 24, 12]:

            train = raw.iloc[:-offset].ffill(limit=2)
            test = raw.iloc[
                len(raw)-offset:len(raw)-offset+HORIZON
            ]

            if train.isna().any():
                raise ValueError("Unresolved training gaps")

            try:
                pred = forecast(train, method, HORIZON)

                if not np.isfinite(pred).all():
                    raise ValueError("Invalid predictions")

                valid = test.notna().to_numpy()

                errors.extend(
                    test.to_numpy()[valid] - pred[valid]
                )

            except Exception as exc:
                print(f"{method} failed: {exc}")
                failed = True
                break

        if failed or not errors:
            continue

        errors = np.asarray(errors)

        mae = np.mean(np.abs(errors))
        rmse = np.sqrt(np.mean(errors ** 2))

        results[method] = rmse

        metrics.append({
            "feature": feature,
            "model": method,
            "mae": mae,
            "rmse": rmse,
            "observations": len(errors),
        })

        print(
            f"{method:25s} "
            f"MAE={mae:.4f} "
            f"RMSE={rmse:.4f}"
        )

    clean = raw.ffill(limit=2)

    if clean.isna().any():
        raise ValueError(f"Unresolved gaps: {feature}")

    for best in sorted(results, key=results.get):

        try:
            prediction = forecast(clean, best, HORIZON)

            if not np.isfinite(prediction).all():
                raise ValueError("Invalid final forecast")

            break

        except Exception as exc:
            print(f"Final fit failed for {best}: {exc}")

    else:
        raise RuntimeError("No usable forecasting model")

    future[feature] = prediction

    for record in metrics:
        if record["feature"] == feature:
            record["selected"] = record["model"] == best

    print(f"SELECTED MODEL: {best}")

    fig, ax = plt.subplots(figsize=(12, 6))

    ax.plot(
        raw.tail(60),
        color="#164B73",
        linewidth=2.5,
        label="Historical observations",
    )

    ax.plot(
        future_dates,
        prediction,
        color="#00897B",
        linewidth=2.5,
        linestyle="--",
        marker="o",
        label=f"Forecast — {best}",
    )

    ax.axvline(
        raw.index[-1],
        color="gray",
        linestyle=":",
    )

    ax.set_title(
        "CreditIQ | " +
        feature.replace("_", " ").title() +
        " Forecast",
        fontsize=16,
        fontweight="bold",
    )

    ax.set_ylabel("Rate (%)")
    ax.grid(alpha=0.3)
    ax.legend()

    fig.tight_layout()

    fig.savefig(
        FIG / f"forecast_{feature}.png",
        dpi=200,
    )

    plt.close(fig)

metrics_df = pd.DataFrame(metrics)

metrics_df.to_csv(
    OUT / "forecast_model_comparison.csv",
    index=False,
)

future.to_csv(
    OUT / "macroeconomic_forecast.csv"
)

future.to_parquet(
    OUT / "macroeconomic_forecast.parquet"
)

print("\n" + "=" * 70)
print("MODEL COMPARISON")
print("=" * 70)

print(metrics_df.round(4).to_string(index=False))

print("\n12-MONTH ECONOMIC FORECAST")

print(future.round(4).to_string())

assert len(future) == 12
assert future.shape[1] == 3
assert np.isfinite(future.to_numpy()).all()
assert future.index.min() > df.index.max()

print("\nFORECASTING PIPELINE COMPLETED")
