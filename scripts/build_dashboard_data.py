"""Export the small files the dashboard reads, from the cleaned DuckDB tables.

Run from anywhere after scripts/build.py:
    python scripts/build_dashboard_data.py

Margin parts are calculated here, per order, so that filtering in the dashboard
never changes how the fixed night store cost was shared out.
"""
import json
import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)  # the raw_* views read data/raw/ relative to the repo root
OUT = ROOT / "dashboard" / "data"
OUT.mkdir(parents=True, exist_ok=True)

cost = json.loads((ROOT / "data/raw/cost_sheet.json").read_text(encoding="utf-8"))
margin = cost["gross_margin_on_goods"]
pack = cost["packaging_cost_per_order"]
store = cost["night_store_cost_per_store_per_night_inr"]

con = duckdb.connect(str(ROOT / "data/zippto.duckdb"), read_only=True)

# Delivered orders only: every dashboard metric is defined on them.
con.execute(f"""
COPY (
    WITH sn AS (
        SELECT store_id, ist_date, COUNT(*) AS n
        FROM orders_delivered WHERE is_night AND is_since_launch GROUP BY 1, 2
    )
    SELECT o.order_id, o.customer_id, o.store_id, o.city, o.ist_date,
           o.ist_hour,
           -- the few orders in the early hours of 23 Nov belong to week 16
           LEAST(16, 1 + date_diff('day', DATE '2026-08-03', o.ist_date) // 7)::TINYINT AS week,
           o.is_night, o.is_since_launch,
           COALESCE(e.experiment_group, 'unassigned') AS experiment_group,
           o.gmv::DOUBLE AS gmv,
           {margin} * (o.gmv - o.discount)::DOUBLE AS goods_margin,
           o.delivery_fee::DOUBLE AS delivery_fee,
           r.rider_cost_per_order::DOUBLE AS rider_cost,
           {pack}::DOUBLE AS packaging_cost,
           CASE WHEN o.is_night AND o.is_since_launch THEN {store}::DOUBLE / sn.n ELSE 0 END AS store_cost,
           (o.delivered_minutes <= o.promised_minutes) AS on_time
    FROM orders_delivered o
    JOIN read_csv('data/raw/cost_rider_by_hour.csv') r ON r.hour = o.ist_hour
    LEFT JOIN sn USING (store_id, ist_date)
    LEFT JOIN raw_experiment e USING (customer_id)
    ORDER BY o.ist_date, o.store_id, o.order_id
) TO 'dashboard/data/orders.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")

# Every assigned customer, so people with no orders still count in the experiment.
con.execute("""
COPY (
    SELECT e.customer_id, e.experiment_group, c.city
    FROM raw_experiment e JOIN raw_customers c USING (customer_id)
    ORDER BY e.customer_id
) TO 'dashboard/data/users.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")

(OUT / "constants.json").write_text(json.dumps({
    "store_cost_per_night": store,
    "night_stores_per_city": dict(con.execute(
        "SELECT city, COUNT(*) FROM raw_stores WHERE lower(night_enabled) = 'true' GROUP BY 1 ORDER BY 1"
    ).fetchall()),
}, indent=2), encoding="utf-8")

for f in sorted(OUT.iterdir()):
    print(f"{f.relative_to(ROOT)}  {f.stat().st_size / 1e6:.2f} MB")
