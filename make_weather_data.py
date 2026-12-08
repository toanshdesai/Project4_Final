"""Brings my Project 2 weather predictor into this project.

Project 2 (../Project2_ML) built a gradient-boosting model that forecasts
Durham's daily high for each of the next 7 days. This script trains that same
model (same code, same tuned settings) on 2000-2021, runs it on every day from
2022 on, and saves the forecasts next to what really happened.

Why retrain instead of loading Project 2's saved model file: that file was
trained on ALL the data, including 2022 onward, so it could be used for live
forecasts. Using it here would mean forecasting days it had already seen,
and the forecasts would look better than they honestly are.

The game then plays on those real days: you plan with the forecast, and the
actual temperature decides how the day goes.

Run it ONCE (about a minute), with Project 2's Python (it has pandas and scikit-learn):

    ../Project2_ML/.venv/bin/python make_weather_data.py

Saves: data/durham_forecasts.csv, one row per day:
    date         the day the forecast was MADE (using weather up to that evening)
    actual       that day's real high, in deg F
    model_d1..7  my model's forecast for 1..7 days later
    same_d1..7   "same as today" forecast (persistence)
    normal_d1..7 the normal high for that date (climatology)
"""

import sys
from pathlib import Path

PROJECT2 = Path(__file__).resolve().parent.parent / "Project2_ML"
sys.path.insert(0, str(PROJECT2))

import json                              # noqa: E402  (these need the path line above)

import pandas as pd                      # noqa: E402

import config                            # noqa: E402  Project 2's settings
from baselines import Climatology, Persistence   # noqa: E402
from features import FeatureBuilder      # noqa: E402
from model import WeekForecaster, make_gbm   # noqa: E402


def main():
    weather = pd.read_csv(config.HISTORY_CSV, index_col="date", parse_dates=True)
    builder = FeatureBuilder()
    X = builder.add_features(weather)
    Y = builder.make_targets(weather)

    # Everything is fitted on the training years only, exactly as in Project 2's test.
    train = X.notna().all(axis=1) & Y.notna().all(axis=1) & (X.index <= config.TRAIN_END)
    settings = json.loads((config.MODEL_DIR / "best_gbm_params.json").read_text())
    print(f"Training on {train.sum():,} days up to {config.TRAIN_END} with settings {settings} ...")
    model = WeekForecaster(lambda: make_gbm(**settings), "Gradient Boosting").fit(X[train], Y[train])
    same = Persistence().fit(X[train], Y[train])
    normal = Climatology().fit(X[train], Y[train])

    # Forecast from every test-period day that has complete features.
    days = X[(X.index >= config.TEST_START) & X.notna().all(axis=1)]
    out = pd.DataFrame({"actual": days["tmax"]}, index=days.index)
    for label, forecaster in (("model", model), ("same", same), ("normal", normal)):
        forecast = forecaster.predict(days)
        for h in config.HORIZONS:
            out[f"{label}_d{h}"] = forecast[f"tmax_d{h}"].round(1)

    Path("data").mkdir(exist_ok=True)
    out.index.name = "date"
    out.to_csv("data/durham_forecasts.csv")
    print(f"Saved data/durham_forecasts.csv: {len(out)} days, {out.index[0].date()} to {out.index[-1].date()}")

    # Check against Project 2's results table: average error in deg F by days ahead.
    print("\nAverage error (deg F) by days ahead:")
    print(f"{'':<8}" + "".join(f"{h:>7}" for h in config.HORIZONS))
    for label in ("model", "same", "normal"):
        errors = [(out[f"{label}_d{h}"] - out["actual"].shift(-h)).abs().mean() for h in config.HORIZONS]
        print(f"{label:<8}" + "".join(f"{e:>7.2f}" for e in errors))


if __name__ == "__main__":
    main()
