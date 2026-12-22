# Zippto Night Owl — are late-night orders making or losing money?

India AI Open 2026 · Round 2 · Data Analyst (Gen AI) · **Build**

Zippto, a 10-minute grocery app, launched midnight–4 AM delivery in four cities eight
weeks ago and waived the delivery fee for a random half of users. The CFO thinks nights
burn cash. Growth says they build a habit. This repo settles it with data.

## Deliverables

| Deliverable | Link |
|---|---|
| Live dashboard | _to be deployed_ |
| Report (CFO memo + 12 answers + queries) | _to be added_ |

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
| `docs/ai_log.md` | Where AI helped, how it was checked, and where it was wrong (M7) |
| `sql/00_sources.sql` | DuckDB views over the raw CSVs, read as text (`all_varchar`) so every cast is explicit later |
| `explore/` | Early scratch profiling scripts, superseded by the EDA notebook |
| `dashboard/app.py` | Streamlit dashboard |
| `requirements.txt` | Python dependencies |

## Reproduce

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
# extract the dataset to data/raw/, then:
python -c "import duckdb; duckdb.connect('zippto.duckdb').execute(open('sql/00_sources.sql', encoding='utf-8').read())"
streamlit run dashboard/app.py
```

## Status

**Day 1 of 6** — repo scaffold, data dictionary, raw source views, placeholder dashboard.
Next: cleaning → unit economics → 12 questions + experiment → dashboard, memo, submission.
