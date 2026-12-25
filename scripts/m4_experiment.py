"""M4 experiment readout: free delivery vs control.

Run from the repo root after scripts/build.py:
    python scripts/m4_experiment.py

Unit of analysis is the customer (randomisation was per customer). Every assigned
customer counts in their arm, including those with no orders (intent-to-treat).
Orders are delivered orders only; refunds are excluded, as in Q6 and Q12.
p-values are two-sided, normal approximation (about 21,000 customers per arm).
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)  # the raw_* views read data/raw/ relative to the repo root

cost = json.loads((ROOT / "data/raw/cost_sheet.json").read_text(encoding="utf-8"))
MARGIN = cost["gross_margin_on_goods"]
PACK = cost["packaging_cost_per_order"]
STORE = cost["night_store_cost_per_store_per_night_inr"]

con = duckdb.connect(str(ROOT / "data/zippto.duckdb"), read_only=True)

# One row per delivered order, with contribution before and after night store cost.
ORDERS = f"""
WITH o AS (
    SELECT o.*,
           {MARGIN} * (o.gmv - o.discount)::DOUBLE + o.delivery_fee::DOUBLE
             - r.rider_cost_per_order::DOUBLE - {PACK} AS cm_before_store
    FROM orders_delivered o
    JOIN read_csv('data/raw/cost_rider_by_hour.csv') r ON r.hour = o.ist_hour
), sn AS (
    SELECT store_id, ist_date, COUNT(*) AS n
    FROM o WHERE is_night AND is_since_launch GROUP BY 1, 2
)
SELECT o.*,
       o.cm_before_store
         - CASE WHEN o.is_night AND o.is_since_launch THEN {STORE} / sn.n ELSE 0 END AS cm_full
FROM o LEFT JOIN sn USING (store_id, ist_date)
"""

# One row per assigned customer.
USERS = f"""
WITH d AS ({ORDERS}),
post AS (
    SELECT customer_id,
           COUNT(*) AS orders,
           COUNT(*) FILTER (WHERE is_night) AS night_orders,
           COUNT(*) FILTER (WHERE NOT is_night) AS day_orders,
           SUM(gmv)::DOUBLE AS gmv,
           COALESCE(SUM(gmv) FILTER (WHERE is_night), 0)::DOUBLE AS night_gmv,
           SUM(cm_before_store) AS cm_before_store,
           SUM(cm_full) AS cm_full,
           COALESCE(SUM(cm_before_store) FILTER (WHERE is_night), 0) AS night_cm_before_store
    FROM d WHERE is_since_launch GROUP BY 1
), pre AS (
    SELECT customer_id, COUNT(*) AS pre_orders, SUM(gmv)::DOUBLE AS pre_gmv
    FROM d WHERE NOT is_since_launch GROUP BY 1
)
SELECT (e.experiment_group = 'free_delivery')::INT AS treat,
       c.city,
       date_diff('day', c.signup_date::DATE, DATE '2026-09-28') AS tenure_days,
       COALESCE(pre_orders, 0) AS pre_orders,
       COALESCE(pre_gmv, 0) AS pre_gmv,
       (COALESCE(pre_orders, 0) > 0)::INT AS pre_active,
       COALESCE(orders, 0) AS orders,
       COALESCE(night_orders, 0) AS night_orders,
       COALESCE(day_orders, 0) AS day_orders,
       (COALESCE(night_orders, 0) > 0)::INT AS night_converted,
       COALESCE(gmv, 0) AS gmv,
       COALESCE(night_gmv, 0) AS night_gmv,
       COALESCE(cm_before_store, 0) AS cm_before_store,
       COALESCE(cm_full, 0) AS cm_full,
       COALESCE(night_cm_before_store, 0) AS night_cm_before_store
FROM raw_experiment e
JOIN raw_customers c USING (customer_id)
LEFT JOIN post USING (customer_id)
LEFT JOIN pre USING (customer_id)
ORDER BY e.customer_id
"""
u = con.execute(USERS).df()
t, c = u[u.treat == 1], u[u.treat == 0]


def p_value(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2))


def diff(a, b):
    """Difference in means (treatment - control), Welch standard error."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = a.mean() - b.mean()
    se = math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return d, se


def ratio(a, num, den):
    """Ratio metric such as AOV, clustered by customer (delta method)."""
    x, y = a[num].to_numpy(float), a[den].to_numpy(float)
    r = x.sum() / y.sum()
    var = (x - r * y).var(ddof=1) / (len(a) * y.mean() ** 2)
    return r, var


print("\n=== 1. Randomisation ===")
n_t, n_c = len(t), len(c)
chi = (n_t - n_c) ** 2 / (n_t + n_c)
print(f"arm sizes: free_delivery {n_t:,}  control {n_c:,}  "
      f"sample-ratio chi2={chi:.3f}  p={p_value(math.sqrt(chi)):.3f}")
for col in ["tenure_days", "pre_orders", "pre_gmv", "pre_active"]:
    d, se = diff(t[col], c[col])
    smd = d / math.sqrt((t[col].var() + c[col].var()) / 2)
    print(f"{col:12s} treat {t[col].mean():10.4f}  control {c[col].mean():10.4f}  "
          f"std.diff {smd:+.4f}  p={p_value(d / se):.3f}")
for city in sorted(u.city.unique()):
    a, b = (t.city == city).astype(float), (c.city == city).astype(float)
    d, se = diff(a, b)
    print(f"share {city:10s} treat {a.mean():.4f}  control {b.mean():.4f}  p={p_value(d / se):.3f}")

print("\n=== 2. Effects since launch (treatment - control) ===")
rows = []
for label, col in [
    ("night conversion (share of users)", "night_converted"),
    ("night orders per user", "night_orders"),
    ("day orders per user", "day_orders"),
    ("all orders per user", "orders"),
    ("night contribution per user, before store", "night_cm_before_store"),
    ("contribution per user, before store cost", "cm_before_store"),
    ("contribution per user, after store cost", "cm_full"),
]:
    d, se = diff(t[col], c[col])
    rows.append((label, t[col].mean(), c[col].mean(), d, se))
for label, num, den in [
    ("night AOV", "night_gmv", "night_orders"),
    ("AOV, all orders", "gmv", "orders"),
]:
    (rt, vt), (rc, vc) = ratio(t, num, den), ratio(c, num, den)
    rows.append((label, rt, rc, rt - rc, math.sqrt(vt + vc)))

pvals = [p_value(d / se) for *_, d, se in rows]
holm, running = [0.0] * len(rows), 0.0
for rank, i in enumerate(np.argsort(pvals)):
    running = max(running, min(1.0, (len(rows) - rank) * pvals[i]))
    holm[i] = running
for (label, mt, mc, d, se), p, ph in zip(rows, pvals, holm):
    print(f"{label:42s} treat {mt:10.4f}  control {mc:10.4f}  diff {d:+9.4f} "
          f"[{d - 1.96 * se:+9.4f}, {d + 1.96 * se:+9.4f}]  "
          f"lift {d / abs(mc):+7.2%}  p={p:.2g}  p_holm={ph:.2g}")

nt, nc = t.night_orders.mean(), c.night_orders.mean()
mt, mc = t.night_cm_before_store.mean() / nt, c.night_cm_before_store.mean() / nc
print(f"night bridge per user: lower margin on baseline orders {(mt - mc) * nc:+.2f}, "
      f"extra orders {(nt - nc) * mt:+.2f}, total {nt * mt - nc * mc:+.2f}")

rng = np.random.default_rng(42)
for col in ["cm_before_store", "cm_full"]:
    a, b = t[col].to_numpy(), c[col].to_numpy()
    boot = [rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean() for _ in range(2000)]
    lo, hi = np.percentile(boot, [2.5, 97.5])
    print(f"bootstrap check, {col}: 95% CI [{lo:+.4f}, {hi:+.4f}]")

print("\n=== 3. Novelty: night orders per assigned user, by week since launch ===")
weekly = con.execute(f"""
    WITH d AS ({ORDERS})
    SELECT (e.experiment_group = 'free_delivery')::INT AS treat, e.customer_id,
           1 + date_diff('day', DATE '2026-09-28', d.ist_date) // 7 AS week,
           COUNT(d.order_id) AS n
    FROM raw_experiment e
    LEFT JOIN d ON d.customer_id = e.customer_id AND d.is_night AND d.is_since_launch
    GROUP BY 1, 2, 3
""").df()
wide = (weekly.pivot_table(index=["treat", "customer_id"], columns="week",
                           values="n", aggfunc="sum", dropna=False)
        .reindex(columns=range(1, 9)))
all_users = weekly[["treat", "customer_id"]].drop_duplicates()
wide = (all_users.set_index(["treat", "customer_id"])
        .join(wide).fillna(0).sort_index())
wt, wc = wide.loc[1], wide.loc[0]
assert len(wt) == n_t and len(wc) == n_c
for w in range(1, 9):
    d, se = diff(wt[w], wc[w])
    print(f"week {w}: treat {wt[w].mean():.4f}  control {wc[w].mean():.4f}  "
          f"diff {d:+.4f} [{d - 1.96 * se:+.4f}, {d + 1.96 * se:+.4f}]  "
          f"lift {d / wc[w].mean():+.1%}")
early = lambda f: (f[1] + f[2]) / 2
late = lambda f: (f[7] + f[8]) / 2
d_early, se_early = diff(early(wt), early(wc))
d_late, se_late = diff(late(wt), late(wc))
change, se_change = diff(late(wt) - early(wt), late(wc) - early(wc))
print(f"weekly effect, weeks 1-2: {d_early:+.4f}   weeks 7-8: {d_late:+.4f}")
print(f"change (late - early): {change:+.4f} "
      f"[{change - 1.96 * se_change:+.4f}, {change + 1.96 * se_change:+.4f}]  "
      f"p={p_value(change / se_change):.3g}")

print("\n=== 4. What the waiver changed: average delivery fee by arm ===")
print(con.execute("""
    SELECT e.experiment_group, o.is_night, COUNT(*) AS orders,
           ROUND(AVG(o.delivery_fee), 3) AS avg_fee,
           COUNT(*) FILTER (WHERE o.delivery_fee = 0) AS zero_fee_orders
    FROM orders_delivered o JOIN raw_experiment e USING (customer_id)
    WHERE o.is_since_launch GROUP BY 1, 2 ORDER BY 2 DESC, 1
""").df().to_string(index=False))

print("\n=== 5. Sensitivity: adjusted for pre-launch differences (regression) ===")
# tenure_days and pre_active differ slightly between arms, so re-estimate each
# effect holding pre-launch orders, GMV, activity, tenure and city constant.
covs = [u[k].to_numpy(float) for k in ["tenure_days", "pre_orders", "pre_gmv", "pre_active"]]
covs += [(u.city == name).to_numpy(float) for name in sorted(u.city.unique())[1:]]
X = np.column_stack([np.ones(len(u)), u.treat.to_numpy(float)] + [v - v.mean() for v in covs])
XtX_inv = np.linalg.inv(X.T @ X)
for col in ["night_converted", "night_orders", "day_orders", "orders",
            "night_cm_before_store", "cm_before_store", "cm_full"]:
    y = u[col].to_numpy(float)
    beta = XtX_inv @ (X.T @ y)
    e = y - X @ beta
    robust = XtX_inv @ ((X * (e ** 2)[:, None]).T @ X) @ XtX_inv
    b, se = beta[1], math.sqrt(robust[1, 1])
    print(f"{col:18s} effect {b:+9.4f} [{b - 1.96 * se:+9.4f}, {b + 1.96 * se:+9.4f}]  "
          f"p={p_value(b / se):.2g}")
