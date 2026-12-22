-- Layer 0: raw sources (views only — nothing is materialised here).
--
-- Everything is read as VARCHAR on purpose. The raw files are messy
-- (mixed timestamp formats, 13 city spellings, "True"/"False" booleans,
-- negative refund rows), so every cast is made explicitly in the cleaning
-- layer and never guessed here.
--
-- Run via scripts/build.py (reads data/raw/, writes data/zippto.duckdb):
--   python scripts/build.py
-- Or run the two SQL files yourself from the repo root:
--   python -c "import duckdb; c=duckdb.connect('data/zippto.duckdb'); c.execute(open('sql/00_sources.sql', encoding='utf-8').read()); c.execute(open('sql/10_clean.sql', encoding='utf-8').read())"
-- Requires the dataset extracted to data/raw/ (see README).

CREATE OR REPLACE VIEW raw_orders AS
SELECT *
FROM read_csv('data/raw/orders.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW raw_customers AS
SELECT *
FROM read_csv('data/raw/customers.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW raw_experiment AS
SELECT *
FROM read_csv('data/raw/experiment_assignment.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW raw_stores AS
SELECT *
FROM read_csv('data/raw/stores.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW raw_riders AS
SELECT *
FROM read_csv('data/raw/riders.csv', header = true, all_varchar = true);

CREATE OR REPLACE VIEW raw_rider_cost AS
SELECT *
FROM read_csv('data/raw/cost_rider_by_hour.csv', header = true, all_varchar = true);
