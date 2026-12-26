"""Bonus: 4-week night demand forecast (delivered night orders by city).

Run from the repo root after scripts/build.py:
    python scripts/bonus_forecast.py

Only 8 weeks of night history exist, so three simple methods are backtested
(forecast from each past week onwards) and the one with the smallest error is used.
The range comes from those backtest errors. It assumes prices, stores and the
experiment stay as they were.
"""
import os
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
con = duckdb.connect(str(ROOT / "data/zippto.duckdb"), read_only=True)
w = con.execute("""
    SELECT 1 + date_diff('day', DATE '2026-09-28', ist_date) // 7 AS week, city, COUNT(*) AS n
    FROM orders_delivered WHERE is_night AND is_since_launch GROUP BY 1, 2
""").df().pivot(index="week", columns="city", values="n").sort_index()
assert list(w.index) == list(range(1, 9))

METHODS = {
    "last week repeated": lambda y, h: np.full(h, y[-1]),
    "mean of last 4 weeks": lambda y, h: np.full(h, y[-4:].mean()),
    "straight-line trend": lambda y, h: np.polyval(np.polyfit(np.arange(len(y)), y, 1),
                                                   np.arange(len(y), len(y) + h)),
}


def backtest(method):
    """Percentage errors when forecasting from week 4, 5, 6 and 7 to the end."""
    errors = []
    for city in w.columns:
        y = w[city].to_numpy(float)
        for origin in range(4, 8):
            pred = method(y[:origin], 8 - origin)
            errors += list((y[origin:] - pred) / pred)
    return np.array(errors)


scores = {name: np.abs(backtest(f)).mean() for name, f in METHODS.items()}
for name, score in scores.items():
    print(f"backtest mean absolute error, {name:22s} {score:.2%}")
best = min(scores, key=scores.get)
low, high = np.percentile(backtest(METHODS[best]), [5, 95])
print(f"\nused: {best}; about 90% of past errors were between {low:+.1%} and {high:+.1%}")

print("\nforecast, night orders per week for each of the 4 weeks from 23 Nov 2026")
total = 0.0
for city in w.columns:
    point = METHODS[best](w[city].to_numpy(float), 4)[0]
    total += point
    print(f"  {city:10s} {point:6.0f}  range {point * (1 + low):6.0f} to {point * (1 + high):6.0f}  "
          f"= {point / 28:4.1f} per store per night")
print(f"  {'all':10s} {total:6.0f}  -> {total * 4:,.0f} night orders in 4 weeks")
