# Cleaning log — Zippto Night Owl (M1)

Date: 22 Dec 2026 (Day 2)
Source: `data/raw/orders.csv` (340,249 rows) and the six other raw files under `data/raw/`
Reproduce: `python scripts/build.py` → builds `data/zippto.duckdb` and runs 50 checks

The raw files and raw SQL Server tables are never modified. The DuckDB views in `sql/00_sources.sql` read every raw column as text; `sql/10_clean.sql` applies the rules below. The dedupe, city, timestamp and test-order rules were first checked in SQL Server (`zippto_night_owl`, schema `clean`, raw schema `dbo` left untouched) and then ported to DuckDB; refund linking was added after review and is mirrored in `sql/tsql/clean_orders.sql`. The original SSMS setup/import files are `sql/tsql/00_create_raw_tables.sql` and `sql/tsql/01_import_raw.sql`; `python scripts/build.py` is the reproducible repo pipeline with 50 assertions.

## Rules fixed for the analysis

| Rule | Definition |
|---|---|
| Grain | One row per `order_id` after cleaning |
| Night | For delivered/cancelled rows, `created_at_ist` hour in 00:00–03:59 (00:00–04:00 IST). For refunds, the original order's `created_at_ist` hour; the refund's own timestamp stays its event time |
| Day | Everything outside the night window |
| Since launch | For delivered/cancelled rows, `created_at_ist >= 2026-09-28 00:00:00` (week 9). For refunds, the original order's `created_at_ist` |
| Delivered answer base | `status = 'DELIVERED'` in `orders_delivered` (clean already excludes test rows) |
| Refund link | On `REFUNDED` rows, `original_order_id = LEFT(order_id, LENGTH(order_id) - 2)`; NULL on all other rows |
| Refunds | Keep `REFUNDED` rows as separate negative-GMV rows, linked to the delivered order they reverse via `original_order_id`. `orders_delivered` excludes refunds; Q2 net GMV and Q9 refund rate use the same link |
| Test orders | Excluded from `orders_clean`; retained in `raw_orders` for audit |

## Stage counts

| Stage | Rows | Removed at this step | What happened |
|---|---:|---:|---|
| `raw_orders` | 340,249 | — | Raw CSV as text |
| `stg_orders_exact_dedup` | 339,116 | 1,133 | Dropped rows identical across all 15 columns |
| `stg_orders_typed` | 339,116 | 0 | City canonicalised, timestamps converted to IST, explicit casts |
| `stg_orders_deduped` | 336,547 | 2,569 | One row per `order_id`; `app` preferred over `legacy_pos` |
| `stg_orders_linked` | 335,647 | 900 | Test rows removed; refunds linked to their delivered original order (`original_order_id`, attributed timestamp) |
| `orders_clean` | 335,647 | 0 | Typed table with IST fields, `original_order_id` and attributed flags |
| `orders_delivered` | 316,981 | 8,661 + 10,005 | View filtered to `status = 'DELIVERED'` |

## Issues found, fixes and before/after counts

### 1. Duplicate order rows

- Raw: **340,249 rows**, **336,547 distinct `order_id`s** → **3,702 extra rows** in **3,702 duplicate pairs** (7,404 rows, every group size 2).
- Breakdown of the 3,702 pairs:
  - **1,133** are identical across all 15 columns (953 `app`+`app`, 180 `legacy_pos`+`legacy_pos`). Removed in the exact-dedupe step.
  - **1,022** differ only in city spelling (892 `app`+`app`, 130 `legacy_pos`+`legacy_pos`): 389 differ only in case/trailing space, 633 are city aliases.
  - **1,547** are cross-source pairs (one `app` + one `legacy_pos`): 775 differ only in `created_at` + `source_system`, 772 also differ in city spelling.
- No pair differs in GMV, status, customer, store, rider or fees.
- Fix: first drop identical rows (`SELECT DISTINCT *`), then keep one row per `order_id`, ordering `app` before `legacy_pos` so the app row wins in cross-source pairs.
- Before → after: **340,249 → 339,116 → 336,547**.

Collation note for the walkthrough: SQL Server's default case-insensitive collation also treats city values that differ only by case/trailing space as equal, so a full-row `ROW_NUMBER` in SSMS removed 1,522 rows in the first step instead of 1,133. In case-sensitive DuckDB, 1,133 are removed first and the remaining 2,569 on `order_id`. The final count is identical: **336,547**.

### 2. City spellings

- Raw: **13 distinct spellings** for **4 cities**; after `LOWER(TRIM(city))` there are 9 normalised keys.
- Fix: map all 9 normalised spellings to the canonical names used by `customers`, `stores` and `riders`:

| Canonical | Normalised inputs | Clean rows |
|---|---|---:|
| Bengaluru | `bengaluru`, `bangalore`, `blr` | 113,433 |
| Mumbai | `mumbai`, `bombay` | 102,716 |
| Gurugram | `gurugram`, `gurgaon` | 60,086 |
| Hyderabad | `hyderabad`, `hyd` | 59,412 |

- Before → after: **13 spellings → 4 canonical values**; clean rows **335,647**; **0** city mismatches against `stores.city`; **0** unknown/null cities.
- SQL Server trap: under the default case-insensitive collation `SELECT city, COUNT(*) GROUP BY city` looked like 4 rows even while four lowercase canonical spellings (`bengaluru`, `mumbai`, `gurugram`, `hyderabad`, 44,796 rows) remained. The mapping explicitly lists all 9 inputs, and checks use case-sensitive comparison; `city` in DuckDB is case-sensitive.

### 3. UTC and IST mixed in `created_at`

- Raw `app`: **238,025 rows**, already naive IST (`YYYY-MM-DD HH:MM:SS`).
- Raw `legacy_pos`: **102,224 rows**, ISO UTC with trailing `Z` (`YYYY-MM-DDTHH:MM:SSZ`).
- Fix: parse `app` as naive IST; parse `legacy_pos` as UTC and add **+05:30** (India has no DST). No timezone conversion is guessed from the column type.
- Before → after: **0 conversion failures**; clean range **2026-08-03 06:00:31 → 2026-11-23 05:03:47 IST**.
- Midnight-window impact (on the clean non-test base):
  - **10,194** rows move to the next calendar date when `legacy_pos` is converted UTC → IST.
  - Using each row's own timestamp: **33,542** night rows (all clean orders) with correct IST vs **30,913** if `legacy_pos` were left naive. Once refunds take their original order's flags, **31,953** clean rows are night (see §4).
  - Night delivered orders since launch: **29,343** correct vs **23,876** naive.
- Raw `created_at` stays in `raw_orders` / staging views for audit; `orders_clean` carries only `created_at_ist` plus `ist_date`, `ist_hour`, `is_night` and `is_since_launch`.

### 4. Refunds are linked negative rows

- Raw **10,128 `REFUNDED` rows**, all with negative GMV, total **−₹34,14,789.14**; after cleaning **10,005 rows**, total **−₹33,74,553.45**.
- Every refund `order_id` is its original order's `order_id` plus `-R` (for example `O0000077-R`). Parsing `LEFT(order_id, LENGTH(order_id) - 2)` gives `original_order_id`.
- Validation on clean data: all **10,005** refunds match exactly one `DELIVERED` order (**10,005 distinct original IDs**), with the same customer, city, store and rider; each refund row is stamped exactly **6 hours** after its original order.
- Fix: keep refunds as separate negative rows and add `original_order_id` to `orders_clean` (NULL on non-refund rows). `orders_delivered` still excludes refunds. For each refund, `is_night` and `is_since_launch` are taken from the original order; `created_at_ist`, `ist_date` and `ist_hour` remain the refund row's own timestamp. No rows were deleted or merged.
- Impact of using the original order's time for refunds:
  - **4,303** refunds switch between night and day if the refund's own timestamp is used instead of the original order's.
  - **33** refunds cross the launch date.
  - Refund rate since launch (refunded GMV ÷ delivered GMV): **night 2.72%, day 1.81%** by original order time, versus **night 3.71%, day 1.66%** by refund-row time.
  - Refunds since launch attributed to original orders: **5,677** (night 1,357; day 4,320).
- Q2 net GMV uses the same link: delivered GMV since launch **₹9,70,03,805.44** minus refunds linked to those delivered orders **₹18,82,781.03** = **₹9,51,21,024.41**. Grouping by city through the link matches grouping with the attributed flags (0 mismatches).
- Checks: all **10,005** negative-GMV rows in `orders_clean` are `REFUNDED`; **0** negative GMV on `DELIVERED` or `CANCELLED`; **0** non-refund rows with `original_order_id`; **0** mismatches in customer, city, store, rider, 6-hour offset or attributed flags.
- Clean status totals: `DELIVERED` **316,981** (GMV ₹17,96,31,206.20), `CANCELLED` **8,661** (₹48,44,611.57), `REFUNDED` **10,005** (−₹33,74,553.45).

### 5. Test orders

- Raw: **917** rows with `is_test = True`; after dedupe: **900** rows removed.
- Evidence: customer `C_TEST_QA`, order IDs start with `T` (`T000…`), every GMV = ₹1.00, and none appear in `customers` or `experiment_assignment`; 870 delivered, 30 cancelled, 0 refunded.
- Fix: exclude `is_test = True` from `orders_clean`; keep the flag and rows in `raw_orders` / staging for audit.
- Before → after: **336,547 → 335,647**.
- Sensitivity if tests were left in: delivered count would be **317,851** instead of **316,981** (+870, +0.27%); night delivered since launch would be **29,422** instead of **29,343** (+79).

### 6. Missing `delivered_minutes`

- Raw: **18,921 nulls**; all are on cancelled or refunded rows.
- After cleaning: `CANCELLED` **8,661** nulls, `REFUNDED` **10,005** nulls, `DELIVERED` **0** nulls.
- Fix: no imputation. On-time % is computed on delivered orders only, where `delivered_minutes` is fully populated.

### 7. Blank `promo_code`

- Raw blank `promo_code` is exactly where `discount = 0`; loaded as NULL, not replaced with a fake code.
- Clean promo mix: NULL **277,075**, `SAVE15` **53,004**, `NIGHT15` **5,568**.

## Snapshot of the clean result

| Metric | Value |
|---|---:|
| Raw order rows | 340,249 |
| Identical rows removed | 1,133 |
| Additional rows removed on `order_id` dedupe | 2,569 |
| Test rows removed | 900 |
| Clean rows (one per `order_id`) | **335,647** |
| Delivered orders | **316,981** |
| Refunds linked to delivered orders | **10,005** (0 unmatched) |
| Night delivered, non-test, since launch | **29,343** |
| Clean city counts | Bengaluru 113,433 · Mumbai 102,716 · Gurugram 60,086 · Hyderabad 59,412 |
| Source mix in `orders_clean` | app 235,529 · legacy_pos 100,118 |

`python scripts/build.py` asserts the headline row counts, city/status totals, refund linkage and attribution, null policy and timestamp bounds (50 checks) and fails with a non-zero exit code if any of them changes.
