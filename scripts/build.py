"""Rebuild data/zippto.duckdb from the raw CSVs and assert the cleaning counts.

Run from the repo root (or anywhere; paths are resolved from this file):

    python scripts/build.py

The raw files are not committed; extract the dataset to data/raw/ first.
The generated database (data/zippto.duckdb) is gitignored.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
SQL_DIR = ROOT / "sql"
DB_PATH = ROOT / "data" / "zippto.duckdb"

RAW_FILES = (
    "orders.csv",
    "customers.csv",
    "experiment_assignment.csv",
    "stores.csv",
    "riders.csv",
    "cost_rider_by_hour.csv",
    "cost_sheet.json",
)

# (label, SQL returning one value, expected value)
CHECKS: list[tuple[str, str, object]] = [
    # Raw layer
    ("raw_orders rows", "SELECT COUNT(*) FROM raw_orders", 340_249),
    ("raw distinct order_id", "SELECT COUNT(DISTINCT order_id) FROM raw_orders", 336_547),
    (
        "raw duplicate order_id rows",
        "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders",
        3_702,
    ),
    (
        "raw legacy_pos rows (UTC)",
        "SELECT COUNT(*) FROM raw_orders WHERE source_system = 'legacy_pos'",
        102_224,
    ),
    (
        "raw app rows (IST)",
        "SELECT COUNT(*) FROM raw_orders WHERE source_system = 'app'",
        238_025,
    ),
    (
        "raw test rows",
        "SELECT COUNT(*) FROM raw_orders WHERE TRY_CAST(is_test AS BOOLEAN)",
        917,
    ),
    (
        "raw city spellings",
        "SELECT COUNT(DISTINCT city) FROM raw_orders",
        13,
    ),
    # Exact dedupe + order_id dedupe
    (
        "identical rows removed",
        "SELECT (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM stg_orders_exact_dedup)",
        1_133,
    ),
    (
        "stg_orders_exact_dedup rows",
        "SELECT COUNT(*) FROM stg_orders_exact_dedup",
        339_116,
    ),
    (
        "order_id duplicate pairs after exact dedupe",
        "SELECT COUNT(*) FROM (SELECT order_id FROM stg_orders_typed GROUP BY order_id HAVING COUNT(*) > 1)",
        2_569,
    ),
    (
        "stg_orders_deduped rows",
        "SELECT COUNT(*) FROM stg_orders_deduped",
        336_547,
    ),
    (
        "duplicate order_id groups after dedupe",
        "SELECT COUNT(*) FROM (SELECT order_id FROM stg_orders_deduped GROUP BY order_id HAVING COUNT(*) > 1)",
        0,
    ),
    # Test removal
    (
        "test rows removed",
        "SELECT COUNT(*) FROM stg_orders_deduped WHERE is_test = TRUE",
        900,
    ),
    (
        "orders_clean rows",
        "SELECT COUNT(*) FROM orders_clean",
        335_647,
    ),
    (
        "orders_clean distinct order_id",
        "SELECT COUNT(DISTINCT order_id) FROM orders_clean",
        335_647,
    ),
    (
        "test customer rows in orders_clean",
        "SELECT COUNT(*) FROM orders_clean WHERE customer_id = 'C_TEST_QA'",
        0,
    ),
    # Status counts
    (
        "orders_delivered rows",
        "SELECT COUNT(*) FROM orders_delivered",
        316_981,
    ),
    (
        "DELIVERED rows in orders_clean",
        "SELECT COUNT(*) FROM orders_clean WHERE status = 'DELIVERED'",
        316_981,
    ),
    (
        "CANCELLED rows in orders_clean",
        "SELECT COUNT(*) FROM orders_clean WHERE status = 'CANCELLED'",
        8_661,
    ),
    (
        "REFUNDED rows in orders_clean",
        "SELECT COUNT(*) FROM orders_clean WHERE status = 'REFUNDED'",
        10_005,
    ),
    # City
    (
        "distinct canonical cities",
        "SELECT COUNT(DISTINCT city) FROM orders_clean",
        4,
    ),
    (
        "city vs store mismatches",
        """
        SELECT COUNT(*)
        FROM orders_clean o
        JOIN raw_stores s USING (store_id)
        WHERE o.city <> s.city
        """,
        0,
    ),
    (
        "unknown city rows in staging",
        "SELECT COUNT(*) FROM stg_orders_typed WHERE city IS NULL",
        0,
    ),
    # Timestamps
    (
        "timestamp conversion failures in staging",
        "SELECT COUNT(*) FROM stg_orders_typed WHERE created_at_ist IS NULL",
        0,
    ),
    (
        "min created_at_ist",
        "SELECT strftime(MIN(created_at_ist), '%Y-%m-%d %H:%M:%S') FROM orders_clean",
        "2026-08-03 06:00:31",
    ),
    (
        "max created_at_ist",
        "SELECT strftime(MAX(created_at_ist), '%Y-%m-%d %H:%M:%S') FROM orders_clean",
        "2026-11-23 05:03:47",
    ),
    # Refunds and delivered_minutes null policy
    (
        "negative GMV rows",
        "SELECT COUNT(*) FROM orders_clean WHERE gmv < 0",
        10_005,
    ),
    (
        "negative GMV outside REFUNDED",
        "SELECT COUNT(*) FROM orders_clean WHERE status <> 'REFUNDED' AND gmv < 0",
        0,
    ),
    (
        "DELIVERED rows with NULL delivered_minutes",
        "SELECT COUNT(*) FROM orders_clean WHERE status = 'DELIVERED' AND delivered_minutes IS NULL",
        0,
    ),
    (
        "CANCELLED rows with NULL delivered_minutes",
        "SELECT COUNT(*) FROM orders_clean WHERE status = 'CANCELLED' AND delivered_minutes IS NULL",
        8_661,
    ),
    (
        "REFUNDED rows with NULL delivered_minutes",
        "SELECT COUNT(*) FROM orders_clean WHERE status = 'REFUNDED' AND delivered_minutes IS NULL",
        10_005,
    ),
    # Headline analysis count
    (
        "night delivered non-test since launch",
        """
        SELECT COUNT(*)
        FROM orders_delivered
        WHERE is_since_launch AND is_night
        """,
        29_343,
    ),
    # Refund linkage and attribution (review fix)
    (
        "refunds with original_order_id",
        "SELECT COUNT(*) FROM orders_clean WHERE status = 'REFUNDED' AND original_order_id IS NOT NULL",
        10_005,
    ),
    (
        "non-refund rows with original_order_id",
        "SELECT COUNT(*) FROM orders_clean WHERE status <> 'REFUNDED' AND original_order_id IS NOT NULL",
        0,
    ),
    (
        "refunds matched to a delivered order",
        """
        SELECT COUNT(*)
        FROM orders_clean r
        JOIN orders_clean d
          ON d.order_id = r.original_order_id
         AND d.status = 'DELIVERED'
        WHERE r.status = 'REFUNDED'
        """,
        10_005,
    ),
    (
        "distinct refund original_order_id",
        "SELECT COUNT(DISTINCT original_order_id) FROM orders_clean WHERE status = 'REFUNDED'",
        10_005,
    ),
    (
        "refunds stamped exactly 6h after original",
        """
        SELECT COUNT(*)
        FROM orders_clean r
        JOIN orders_clean d ON d.order_id = r.original_order_id
        WHERE r.status = 'REFUNDED'
          AND r.created_at_ist - d.created_at_ist = INTERVAL 6 HOUR
        """,
        10_005,
    ),
    (
        "refund/original customer mismatches",
        """
        SELECT COUNT(*)
        FROM orders_clean r
        JOIN orders_clean d ON d.order_id = r.original_order_id
        WHERE r.status = 'REFUNDED' AND r.customer_id <> d.customer_id
        """,
        0,
    ),
    (
        "refund/original city mismatches",
        """
        SELECT COUNT(*)
        FROM orders_clean r
        JOIN orders_clean d ON d.order_id = r.original_order_id
        WHERE r.status = 'REFUNDED' AND r.city <> d.city
        """,
        0,
    ),
    (
        "refund/original store or rider mismatches",
        """
        SELECT COUNT(*)
        FROM orders_clean r
        JOIN orders_clean d ON d.order_id = r.original_order_id
        WHERE r.status = 'REFUNDED'
          AND (r.store_id <> d.store_id OR r.rider_id <> d.rider_id)
        """,
        0,
    ),
    (
        "refund/original night or launch flag mismatches",
        """
        SELECT COUNT(*)
        FROM orders_clean r
        JOIN orders_clean d ON d.order_id = r.original_order_id
        WHERE r.status = 'REFUNDED'
          AND (r.is_night <> d.is_night OR r.is_since_launch <> d.is_since_launch)
        """,
        0,
    ),
    (
        "refunds whose own time switches night flag",
        """
        SELECT COUNT(*)
        FROM orders_clean
        WHERE status = 'REFUNDED'
          AND is_night <> (ist_hour IN (0, 1, 2, 3))
        """,
        4_303,
    ),
    (
        "refunds whose own time switches launch flag",
        """
        SELECT COUNT(*)
        FROM orders_clean
        WHERE status = 'REFUNDED'
          AND is_since_launch <> (created_at_ist >= TIMESTAMP '2026-09-28 00:00:00')
        """,
        33,
    ),
    (
        "refunds since launch (attributed to original)",
        "SELECT COUNT(*) FROM orders_clean WHERE status = 'REFUNDED' AND is_since_launch",
        5_677,
    ),
    (
        "night refund rate since launch (%)",
        """
        WITH d AS (SELECT * FROM orders_clean WHERE status = 'DELIVERED'),
             r AS (SELECT * FROM orders_clean WHERE status = 'REFUNDED')
        SELECT CAST(ROUND(-SUM(r.gmv) / SUM(d.gmv) * 100, 2) AS DOUBLE)
        FROM d
        LEFT JOIN r ON r.original_order_id = d.order_id
        WHERE d.is_since_launch AND d.is_night
        """,
        2.72,
    ),
    (
        "day refund rate since launch (%)",
        """
        WITH d AS (SELECT * FROM orders_clean WHERE status = 'DELIVERED'),
             r AS (SELECT * FROM orders_clean WHERE status = 'REFUNDED')
        SELECT CAST(ROUND(-SUM(r.gmv) / SUM(d.gmv) * 100, 2) AS DOUBLE)
        FROM d
        LEFT JOIN r ON r.original_order_id = d.order_id
        WHERE d.is_since_launch AND NOT d.is_night
        """,
        1.81,
    ),
    (
        "delivered GMV since launch",
        """
        SELECT CAST(ROUND(SUM(gmv), 2) AS DOUBLE)
        FROM orders_clean
        WHERE status = 'DELIVERED' AND is_since_launch
        """,
        97_003_805.44,
    ),
    (
        "refund GMV since launch",
        """
        SELECT CAST(ROUND(SUM(gmv), 2) AS DOUBLE)
        FROM orders_clean
        WHERE status = 'REFUNDED' AND is_since_launch
        """,
        -1_882_781.03,
    ),
    (
        "net GMV since launch",
        """
        SELECT CAST(ROUND(SUM(gmv), 2) AS DOUBLE)
        FROM orders_clean
        WHERE status IN ('DELIVERED', 'REFUNDED') AND is_since_launch
        """,
        95_121_024.41,
    ),
    (
        "net GMV by city via link matches attributed flags",
        """
        WITH via_link AS (
            SELECT d.city, SUM(d.gmv) + COALESCE(SUM(r.gmv), 0) AS net_gmv
            FROM (SELECT * FROM orders_clean WHERE status = 'DELIVERED' AND is_since_launch) d
            LEFT JOIN (SELECT * FROM orders_clean WHERE status = 'REFUNDED') r
              ON r.original_order_id = d.order_id
            GROUP BY d.city
        ),
        via_flags AS (
            SELECT city, SUM(gmv) AS net_gmv
            FROM orders_clean
            WHERE is_since_launch AND status IN ('DELIVERED', 'REFUNDED')
            GROUP BY city
        )
        SELECT COUNT(*)
        FROM via_link l
        FULL OUTER JOIN via_flags f USING (city)
        WHERE l.net_gmv IS DISTINCT FROM f.net_gmv
        """,
        0,
    ),
]


def run_checks(con: duckdb.DuckDBPyConnection) -> list[tuple[str, object, object, bool]]:
    results = []
    for label, sql, expected in CHECKS:
        actual = con.execute(sql).fetchone()[0]
        results.append((label, actual, expected, actual == expected))
    return results


def main() -> int:
    missing = [name for name in RAW_FILES if not (RAW_DIR / name).is_file()]
    if missing:
        print("Missing raw file(s) under data/raw/:")
        for name in missing:
            print(f"  - {name}")
        print("Extract the dataset to data/raw/ and run again.")
        return 1

    # SQL files reference data/raw/ relative to the repo root.
    os.chdir(ROOT)

    # Rebuild from scratch so stale tables cannot mask a failed build.
    for path in (DB_PATH, DB_PATH.with_name(DB_PATH.name + ".wal")):
        if path.exists():
            path.unlink()

    con = duckdb.connect(str(DB_PATH))
    try:
        for name in ("00_sources.sql", "10_clean.sql"):
            sql = (SQL_DIR / name).read_text(encoding="utf-8")
            con.execute(sql)

        results = run_checks(con)
    finally:
        con.close()

    failed = [r for r in results if not r[3]]
    for label, actual, expected, ok in results:
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {label}: {actual!r}" + ("" if ok else f" (expected {expected!r})"))

    print()
    if failed:
        print(f"{len(failed)} of {len(results)} checks FAILED — database left at {DB_PATH.relative_to(ROOT)}")
        return 1

    print(f"Built {DB_PATH.relative_to(ROOT)} — {len(results)} checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
