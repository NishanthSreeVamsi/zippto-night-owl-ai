# Zippto Night Owl — are late-night orders making or losing money?

India AI Open 2026 · Round 2 · Data Analyst (Gen AI) · **Build**

Zippto, a 10-minute grocery app, launched midnight–4 AM delivery in four cities eight
weeks ago and waived the delivery fee for a random half of users. The CFO thinks nights
burn cash. Growth says they build a habit. This repo settles it with data.

## Deliverables

| Deliverable | Link |
|---|---|
| Live dashboard | https://zippto-night-owl-ai.streamlit.app (metrics, filters, experiment view and drill-down) |
| Report (CFO memo + 12 answers + queries) | https://docs.google.com/document/d/1sYfmrV5augtF6DvBr4iPZHacXXLsCCs8vK9fIOEL-g0/edit |

## Data

Source: [Zippto Night Owl dataset v1.1](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) — ~340k order rows, 16 weeks (3 Aug – 23 Nov 2026). v1.1 adds `questions.md` and a README; the data files are identical to v1 (checked file by file). The 12 business questions and their definitions are in [`docs/questions.md`](docs/questions.md).

The raw files are **not committed**. Download the zip and extract it to `data/raw/`:

```
data/raw/
  orders.csv  customers.csv  stores.csv  riders.csv
  experiment_assignment.csv  cost_rider_by_hour.csv  cost_sheet.json
```

See [`docs/data_dictionary.md`](docs/data_dictionary.md) for the schema of every file.

## Repo map

| Path | What it is |
|---|---|
| `notebooks/01_eda.ipynb` | Executed exploratory analysis — shapes, nulls, duplicates, city spellings, UTC/IST timestamps, status/refunds, experiment mix, store-night grid |
| `docs/data_dictionary.md` | Schema of the 7 source files — columns, types, nulls, relationships, known issues |
| `docs/questions.md` | The 12 business questions and the definitions they use |
| `sql/00_sources.sql` | DuckDB views over the raw CSVs, read as text (`all_varchar`) so every cast is explicit later |
| `sql/10_clean.sql` | Reproducible DuckDB cleaning pipeline — city mapping, IST conversion, dedupe (`app` preferred), test removal, refund linking; typed `orders_clean` + `orders_delivered` |
| `sql/tsql/00_create_raw_tables.sql` | Original SQL Server setup — database, raw `dbo` tables as text, `clean` schema and cost sheet |
| `sql/tsql/01_import_raw.sql` | Original SQL Server import — BULK INSERT of the seven raw CSVs (update the path if the repo is cloned elsewhere) |
| `sql/tsql/clean_orders.sql` | My original T-SQL cleaning script, kept in sync with `sql/10_clean.sql` (refund link and attributed flags included; headline checks at the end) |
| `queries/all_12_queries.sql` | All 12 question queries in one runnable script (SQL Server) |
| `docs/answers.md` | Answer table for the 12 questions, with notes and the SQL for each |
| `queries/` | Answer queries for the 12 business questions (SQL Server) |
| `scripts/build.py` | Reproducible repo build with assertions — rebuilds `data/zippto.duckdb` from the raw CSVs and fails unless all 50 checks pass |
| `docs/cleaning_log.md` | M1 data-quality log — every issue, rows affected, fix, before/after counts, refund linkage |
| `docs/ai_log.md` | Where AI helped, how it was checked, and where it was wrong (M7) |
| `explore/` | Early scratch profiling scripts, superseded by the EDA notebook |
| `dashboard/app.py` | Streamlit dashboard: overview, unit economics, experiment and drill-down |
| `dashboard/metrics.py` | Metric definitions used by the dashboard |
| `dashboard/data/` | Small preprocessed files the deployed dashboard reads |
| `scripts/build_dashboard_data.py` | Exports `dashboard/data/` from the cleaned tables |
| `scripts/check_dashboard.py` | Checks dashboard numbers against the answers and renders the app |
| `scripts/m4_experiment.py` | Experiment analysis: randomisation, effects, novelty, sensitivity |
| `docs/experiment_readout.md` | M4 experiment readout |
| `docs/report.md` | Report: CFO memo, data quality, unit economics, 12 answers, experiment, AI judgment |
| `scripts/m2_unit_economics.py` | Unit economics tables and the store figures in the memo |
| `scripts/bonus_day_orders.py` | Bonus: do night users order more in the day |
| `scripts/bonus_forecast.py` | Bonus: 4-week night demand forecast |
| `requirements.txt` | Python dependencies |

## Reproduce

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
# extract the dataset to data/raw/, then:
python scripts/build.py
python scripts/build_dashboard_data.py
python scripts/check_dashboard.py
python scripts/m4_experiment.py
streamlit run dashboard/app.py
```

`scripts/build.py` is the reproducible repo path: it writes `data/zippto.duckdb` (gitignored) and exits non-zero if any of the 50 checks changes.

**Original SQL Server / SSMS path (optional):** run in order in SSMS, or with `sqlcmd`:

1. `sql/tsql/00_create_raw_tables.sql` — creates the database, raw `dbo` tables and `clean` schema.
2. `sql/tsql/01_import_raw.sql` — loads the raw CSVs (edit the path to your local `data/raw/`).
3. `sql/tsql/clean_orders.sql` — builds `CLEAN.ORDERS` with the same rules as DuckDB, including refund linking and headline checks.

The DuckDB build is what `scripts/build.py` and the dashboard use; the T-SQL files are the original SSMS work kept in sync.

## Progress log

### 21 Dec 2026 — Day 1: setup and data exploration

- Set up the repo, README and requirements, with raw data kept out of git.
- Profiled all seven source files and wrote the data dictionary (`docs/data_dictionary.md`).
- Ran exploratory analysis in `notebooks/01_eda.ipynb`: duplicates, city spellings, UTC/IST timestamps, refunds, experiment mix and the store-night grid.
- Added DuckDB views over the raw CSVs (`sql/00_sources.sql`) and a placeholder Streamlit dashboard.
- Started the AI usage log (`docs/ai_log.md`).

### 22 Dec 2026 — Day 2: data quality and cleaning (M1)

**Process**

1. Imported the seven raw files into local SQL Server (`zippto_night_owl`) as text tables, left the raw `dbo` tables untouched, and profiled `orders` and the lookup tables there.
2. Built `clean.orders` in a separate schema and checked the cleaning rules directly in SQL Server: identical-row removal, city canonicalisation, UTC → IST conversion, dedupe on `order_id` (keep `app`), and test-order exclusion.
3. Ported the same rules to DuckDB in `sql/10_clean.sql`, added refund linking (`original_order_id`, with `is_night` and `is_since_launch` taken from the original order for refunds), and wrote `scripts/build.py` to rebuild `data/zippto.duckdb` from the CSVs and assert the counts. All 50 checks pass. The original T-SQL script (`sql/tsql/clean_orders.sql`) now mirrors the same logic, including the refund link, attributed flags and headline checks.

**What I found**

- **Duplicates:** 340,249 raw rows → 336,547 distinct `order_id`s. There are 3,702 duplicate pairs (7,404 rows); 1,133 pairs are identical across all 15 columns, and the rest differ only in city spelling or source/timestamp. Dropped identical rows first (1,133), then deduplicated on `order_id`, keeping `app` over `legacy_pos` (2,569 removed).
- **Cities:** 13 raw spellings → 4 canonical cities after mapping all 9 `LOWER(TRIM(city))` forms. Final rows: Bengaluru 113,433 · Mumbai 102,716 · Gurugram 60,086 · Hyderabad 59,412. Zero mismatches with `stores.city`.
- **Mixed timestamps:** `app` (238,025 rows) is naive IST; `legacy_pos` (102,224 rows) is ISO UTC. Converted legacy timestamps to IST with +05:30; 0 failures. This matters for the midnight window: 10,194 clean rows move to the next calendar date, and night delivered since launch is 29,343 with IST vs 23,876 if legacy UTC is left naive.
- **Refunds:** 10,128 raw `REFUNDED` rows are negative rows (10,005 after cleaning, −₹33,74,553.45). Every refund `order_id` is its original order's ID plus `-R`: all 10,005 link to one `DELIVERED` order (same customer, city, store and rider), stamped exactly 6 hours after it. Kept as separate negative rows with `original_order_id`; `is_night` and `is_since_launch` come from the original order, not the refund row's time. Otherwise 4,303 refunds would switch night/day and 33 would cross the launch date, and the refund rate since launch would read 3.71% night / 1.66% day instead of the correct **2.72% night / 1.81% day**. Q2 net GMV uses the same link.
- **Test orders:** 917 raw `is_test = True` rows (900 after dedupe) — customer `C_TEST_QA`, GMV ₹1, absent from customers/experiment. Removed → 335,647 clean orders. Leaving them in would report 317,851 delivered instead of 316,981.
- **Missing delivery times:** 18,921 raw `delivered_minutes` nulls; after cleaning CANCELLED 8,661 and REFUNDED 10,005, with **0 on DELIVERED** — no imputation needed for on-time %.

**Verified totals**

| Metric | Value |
|---|---:|
| Raw order rows | 340,249 |
| Clean orders (one per `order_id`, non-test) | **335,647** |
| Delivered orders | **316,981** |
| Cancelled / refunded | 8,661 / 10,005 |
| Refunds linked to delivered orders | 10,005 |
| Night delivered, non-test, since launch | **29,343** |

Full issue-by-issue notes: [`docs/cleaning_log.md`](docs/cleaning_log.md).

### 23 Dec 2026 — Day 3: experiment (Q12)

- Wrote and ran the Q12 experiment query in `queries/q12_experiment_night_orders.sql` (SQL Server).
- **Q12 (delivered orders only, all assigned users in the denominator):**
  - `free_delivery`: 15,754 night orders / 21,098 assigned users = **0.7467** night orders per assigned user
  - `control`: 13,589 / 20,902 = **0.6501** night orders per assigned user
  - **Lift: +14.855%**
- Sensitivity: including cancelled night orders gives 16,451 / 21,098 vs 14,145 / 20,902 = **+15.22%**; the delivered-only figure follows the `questions.md` definition.
- Experiment readout split: users with at least one night order **21.53%** (4,542) in free-delivery vs **21.18%** (4,426) in control (~+1.6%); night orders per night-active user **3.47** vs **3.07** (~+13.0%) — the lift is concentrated in ordering frequency, not in more users trying night orders. Significance not yet tested.

### 24 Dec 2026 — Day 4: the 12 business questions

- Answered all 12 questions; answer table with queries in [`docs/answers.md`](docs/answers.md), runnable script in `queries/all_12_queries.sql`.
- Night orders since launch: 16.89% of delivered orders. Contribution margin per order: **−₹21.52 night**, ₹97.17 day (refunds excluded).
- Before night store cost a night order earns ₹48.71; the loss comes from the fixed ₹2,300 per store-night.
- Still open: experiment significance and confidence intervals, dashboard metrics and filters, CFO memo and report.

### 25 Dec 2026 — Day 5: experiment readout (M4) and dashboard (M5)

- Experiment readout in [`docs/experiment_readout.md`](docs/experiment_readout.md): night orders +14.85% on average, fading to zero by week 8; night contribution per customer −₹12.48.
- Dashboard built: six metrics, four filters, margin build-up, city × hour band grid, break-even by city, experiment view and drill-down.
- Gurugram and Hyderabad account for 84% of the night loss.

### 26 Dec 2026 — Day 6: CFO memo and report

- Added the report with the one-page CFO memo and linked the public copy.
- Added `scripts/m2_unit_economics.py`, which reproduces the margin tables and store figures.
- Corrected the Q12 sensitivity figure in `docs/answers.md`.
- Added two bonus analyses (day orders of night users, 4-week night forecast) to the report.

## Status

**Day 6** — 12 questions answered, experiment readout, dashboard, CFO memo and report done.
Next: final checks and submission.
