# Data dictionary — Zippto Night Owl v1

Source: `zippto_night_owl_v1.zip` (India AI Open Round 2 dataset release).
All CSVs are text on disk; "Type" below is the logical type to cast to.

| File | Rows | Cols | Grain |
|---|---:|---:|---|
| `orders.csv` | 340,249 | 15 | one row per order — **after dedupe: 336,547 order_ids** |
| `customers.csv` | 42,000 | 3 | one row per customer |
| `experiment_assignment.csv` | 42,000 | 3 | one row per assigned customer |
| `stores.csv` | 28 | 3 | one row per store |
| `riders.csv` | 240 | 2 | one row per rider |
| `cost_rider_by_hour.csv` | 24 | 2 | one row per IST hour |
| `cost_sheet.json` | — | 4 keys | cost parameters |

## 1. orders.csv — 340,249 × 15 (fact table)

| Column | Type | Nulls | Distinct | Notes |
|---|---|---|---:|---|
| `order_id` | text | 0 | 336,547 | format `O0000001`; **3,702 rows share an order_id** → not unique as-is |
| `customer_id` | text | 0 | 40,403 | format `C000000` → customers |
| `store_id` | text | 0 | 28 | `SBEN00…` → stores; all resolve |
| `rider_id` | text | 0 | 240 | `RBEN000…` → riders |
| `city` | text | 0 | **13** | raw spellings for 4 cities — see mapping below |
| `created_at` | timestamp text | 0 | high | **two formats**: `app` → naive `YYYY-MM-DD HH:MM:SS` (IST); `legacy_pos` → ISO `…T…Z` (UTC) |
| `source_system` | text | 0 | 2 | `app` 238,025 / `legacy_pos` 102,224 |
| `status` | text | 0 | 3 | `DELIVERED` 321,328 / `REFUNDED` 10,128 / `CANCELLED` 8,793 |
| `gmv` | float | 0 | high | −3,166.67 to 4,088.40; **negative on exactly the 10,128 refund rows** |
| `discount` | float | 0 | 5,120 | 0 to 75; zero on 280,899 rows |
| `delivery_fee` | float | 0 | 3 | 0 / 15 / 25 |
| `promo_code` | text | **280,899** | 2 | blank = no promo; `SAVE15`, `NIGHT15` |
| `promised_minutes` | int | 0 | 2 | 10 or 15 |
| `delivered_minutes` | float | **18,921** | 24 | 4 to 27; null = no delivery time recorded. **All nulls are on CANCELLED (8,793) or REFUNDED (10,128) rows — 0 on DELIVERED** |
| `is_test` | bool text | 0 | 2 | `True` = 917 rows |

### City mapping (13 raw → 4 canonical)

| Canonical | Raw spellings |
|---|---|
| Bengaluru | `Bengaluru`, `bengaluru`, `Bangalore`, `BLR` |
| Mumbai | `Mumbai`, `mumbai`, `Bombay` |
| Gurugram | `Gurugram`, `gurugram`, `Gurgaon` |
| Hyderabad | `Hyderabad`, `hyderabad`, `Hyd` |

## 2. customers.csv — 42,000 × 3

| Column | Type | Nulls | Distinct | Notes |
|---|---|---|---:|---|
| `customer_id` | text | 0 | 42,000 | unique key |
| `city` | text | 0 | 4 | canonical spellings only (clean) |
| `signup_date` | date text | 0 | 400 | earliest 2025-06-30 |

## 3. experiment_assignment.csv — 42,000 × 3

| Column | Type | Nulls | Distinct | Notes |
|---|---|---|---:|---|
| `customer_id` | text | 0 | 42,000 | unique; 100% match to customers |
| `experiment_group` | text | 0 | 2 | `control` 20,902 / `free_delivery` 21,098 |
| `assigned_at` | date text | 0 | 1 | every row = `2026-09-28` (launch day) |

## 4. stores.csv — 28 × 3

| Column | Type | Nulls | Distinct | Notes |
|---|---|---|---:|---|
| `store_id` | text | 0 | 28 | unique key |
| `city` | text | 0 | 4 | 7 stores per city |
| `night_enabled` | bool text | 0 | 2 | `True` = 16 (4 per city), `False` = 12 |

## 5. riders.csv — 240 × 2

| Column | Type | Nulls | Notes |
|---|---|---|---|
| `rider_id` | text | 0 | unique key |
| `city` | text | 0 | 4 canonical values |

## 6. cost_rider_by_hour.csv — 24 × 2

| Column | Type | Notes |
|---|---|---|
| `hour` | int | 0–23 — lookup key is the **IST** hour |
| `rider_cost_per_order` | float | 0–3 → 58; 4–5 and 22–23 → 42; 6–21 → 34 |

## 7. cost_sheet.json — parameters

```json
{
  "gross_margin_on_goods": 0.22,
  "packaging_cost_per_order": 7.0,
  "night_store_cost_per_store_per_night_inr": 2300.0,
  "notes": "Net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00-04:00 IST) since launch, spread over that store-night's orders."
}
```

## Relationships

```
orders.customer_id  → customers.customer_id      917 order-customers absent (the 917 is_test rows)
orders.store_id     → stores.store_id            all 28 resolve; order.city == store.city after normalising
orders.rider_id     → riders.rider_id            240 riders
orders.created_at (IST hour) → cost_rider_by_hour.hour
experiment.customer_id → customers.customer_id   42,000 = 42,000, full match
orders.city (13 raw) → customers.city / stores.city (4 canonical)
```

## Issues visible from the schema (to resolve in cleaning)

| # | Issue | Evidence |
|---|---|---|
| 1 | Duplicate order rows | 3,702 rows share an `order_id`; 1,133 exact duplicates |
| 2 | City spellings | 13 raw values for 4 cities |
| 3 | UTC / IST mixed in one column | `legacy_pos` ISO `Z` (UTC) vs `app` naive (IST) — 102,224 UTC rows |
| 4 | Refunds are linked negative rows | 10,128 `REFUNDED` rows, all negative `gmv`; each `order_id` is the original order id + `-R` and is stamped 6 hours after it |
| 5 | Test orders | 917 `is_test = True` rows; not in customers / experiment |
| 6 | Missing delivery time | 18,921 `delivered_minutes` nulls (5.56%) — **all on CANCELLED or REFUNDED rows; 0 on DELIVERED**, so on-time % needs no null policy (see `notebooks/01_eda.ipynb` §9) |
| 7 | Blank promo vs zero discount | `promo_code` blank exactly where `discount = 0` (280,899) |
