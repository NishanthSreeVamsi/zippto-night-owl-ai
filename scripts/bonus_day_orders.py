"""Bonus: do night users order more during the day too?

Run from the repo root after scripts/build.py:
    python scripts/bonus_day_orders.py

Main result (view 1): the change in day orders, before launch to after, for night
users against everyone else, on a fixed set of customers. It passes a pre-launch
placebo. Night ordering is the customer's own choice, so this is an association.
Views 2 and 3 filter customers by later activity; they are kept to show that the
filtering itself creates a gap (view 3 also "finds" one before launch).
The randomised free-delivery experiment is the only causal check. Delivered orders only.
"""
import math
import os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
con = duckdb.connect(str(ROOT / "data/zippto.duckdb"), read_only=True)

orders = con.execute("""
    SELECT customer_id, is_night, is_since_launch,
           1 + date_diff('day', DATE '2026-08-03', ist_date) // 7 AS week
    FROM orders_delivered
""").df()
# Only customers who existed for the whole 16 weeks, so "before" is comparable.
cust = con.execute("""
    SELECT customer_id FROM raw_customers
    WHERE signup_date::DATE <= DATE '2026-08-03' AND customer_id <> 'C_TEST_QA'
""").df().set_index("customer_id")
orders["week"] = orders.week.clip(upper=16)
day = orders[~orders.is_night]
night = orders[orders.is_night & orders.is_since_launch]


def per_week(frame, first, last):
    """Day orders per customer per week in a range of weeks."""
    counts = frame[frame.week.between(first, last)].groupby("customer_id").size()
    return counts.reindex(cust.index, fill_value=0) / (last - first + 1)


def line(label, values_a, values_b):
    a, b = np.asarray(values_a, float), np.asarray(values_b, float)
    d = a.mean() - b.mean()
    se = math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    print(f"{label:52s} night {a.mean():+.4f} (n={len(a):,})  other {b.mean():+.4f} (n={len(b):,})  "
          f"gap {d:+.4f} [{d - 1.96 * se:+.4f}, {d + 1.96 * se:+.4f}]")


pre = per_week(day, 1, 8)
print(f"customers signed up before 3 Aug: {len(cust):,}")
print(f"pre-launch day orders per week: all {pre.mean():.4f}\n")

# View 1 and 2: the change in day orders, before launch to after.
post = per_week(day, 9, 16)
change = post - pre
is_night = cust.index.isin(night.customer_id)
print("Change in day orders per week (weeks 9-16 minus weeks 1-8)")
line("1. MAIN: all customers", change[is_night], change[~is_night])
line("   placebo, weeks 5-8 minus 1-4 (before launch)",
     (per_week(day, 5, 8) - per_week(day, 1, 4))[is_night],
     (per_week(day, 5, 8) - per_week(day, 1, 4))[~is_night])
for label, weeks in [("weeks 1-8", (1, 8)), ("weeks 9-16", (9, 16))]:
    line(f"   day orders per week, {label}", per_week(day, *weeks)[is_night], per_week(day, *weeks)[~is_night])
active = cust.index.isin(orders[orders.is_since_launch].customer_id)
line("2. rejected: keep only customers active after launch", change[is_night], change[~is_night & active])

# View 3: decide who is a night user in weeks 9-12, measure day orders in weeks
# 13-16, so the outcome does not overlap with how the groups were chosen. Compare
# only customers with the same number of pre-launch day orders.
adopter = cust.index.isin(night[night.week <= 12].customer_id)
seen = cust.index.isin(orders[orders.week.between(9, 12)].customer_id)
later = per_week(day, 13, 16) - pre
frame = pd.DataFrame({"adopter": adopter, "change": later.values,
                      "stratum": (pre * 8).round().clip(upper=12).astype(int).values})[seen]
gap = var = weight = 0.0
for _, s in frame.groupby("stratum"):
    a, b = s[s.adopter].change, s[~s.adopter].change
    if len(a) > 1 and len(b) > 1:
        gap += len(a) * (a.mean() - b.mean())
        var += len(a) ** 2 * (a.var() / len(a) + b.var() / len(b))
        weight += len(a)
gap, se = gap / weight, math.sqrt(var) / weight
base = pre[adopter & seen].mean()
print(f"\n3. rejected: matched, filtered on activity: gap {gap:+.4f} per week "
      f"[{gap - 1.96 * se:+.4f}, {gap + 1.96 * se:+.4f}]  "
      f"({weight:,.0f} night users; {gap / base:+.1%} of their pre-launch rate)")
# Placebo: the same method must show about no gap before night delivery existed.
# (Uses weeks 5-8 against weeks 1-4, with groups still taken from weeks 9-12.)
early = per_week(day, 1, 4)
fake = pd.DataFrame({"adopter": adopter, "change": (per_week(day, 5, 8) - early).values,
                     "stratum": (early * 4).round().clip(upper=8).astype(int).values})[seen]
g = w = v = 0.0
for _, s in fake.groupby("stratum"):
    a, b = s[s.adopter].change, s[~s.adopter].change
    if len(a) > 1 and len(b) > 1:
        g += len(a) * (a.mean() - b.mean())
        v += len(a) ** 2 * (a.var() / len(a) + b.var() / len(b))
        w += len(a)
g, se = g / w, math.sqrt(v) / w
print(f"   placebo before launch: gap {g:+.4f} [{g - 1.96 * se:+.4f}, {g + 1.96 * se:+.4f}]")

# Causal check: free delivery was random and raised night orders. Did day orders move?
arms = con.execute("""
    SELECT e.customer_id, e.experiment_group,
           COUNT(o.order_id) FILTER (WHERE o.is_night) AS night_orders,
           COUNT(o.order_id) FILTER (WHERE NOT o.is_night) AS day_orders
    FROM raw_experiment e
    LEFT JOIN orders_delivered o ON o.customer_id = e.customer_id AND o.is_since_launch
    GROUP BY 1, 2
""").df()
t, c = arms[arms.experiment_group == "free_delivery"], arms[arms.experiment_group == "control"]
print("\nExperiment (random groups), orders per customer over 8 weeks")
for col in ["night_orders", "day_orders"]:
    d = t[col].mean() - c[col].mean()
    se = math.sqrt(t[col].var() / len(t) + c[col].var() / len(c))
    print(f"   {col:13s} free minus control {d:+.4f} [{d - 1.96 * se:+.4f}, {d + 1.96 * se:+.4f}]")
