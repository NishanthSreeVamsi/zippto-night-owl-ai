# Zippto Night Owl: report

Are late-night orders making or losing money? · India AI Open 2026, Round 2, Data Analyst (Gen AI), Build

[Live dashboard](https://zippto-night-owl-ai.streamlit.app) · [Repository](https://github.com/NishanthSreeVamsi/zippto-night-owl-ai)

## 1. CFO memo

**To:** CFO · **Subject:** Night delivery (00:00–04:00 IST), first 8 weeks

### Decision

1. **End the free night delivery offer.**
2. **In Hyderabad and Gurugram, run one night store per city for 4 weeks.** Keep it only if at least 55% of night orders survive and on-time delivery holds. Otherwise stop night delivery in that city.
3. **Keep Bengaluru and Mumbai open**, and track orders per store per night weekly.

Nights lose money today: **−₹21.52 per order, −₹6.32 lakh in 8 weeks**, against +₹97.17 per day order.

### Evidence

**1. The loss is the night store cost.** A night order earns ₹48.71 after rider and packaging. A store costs ₹2,300 a night, so it needs about 47 orders; it gets 33.

**2. Two cities cause 84% of the loss.**

| City | Night orders per store per night | Needed | Margin per night order | 8-week result |
|---|---:|---:|---:|---:|
| Bengaluru | 45.0 | 46.6 | −₹1.77 | −₹0.18 lakh |
| Mumbai | 40.1 | 47.9 | −₹9.41 | −₹0.84 lakh |
| Gurugram | 23.4 | 48.2 | −₹50.65 | −₹2.65 lakh |
| Hyderabad | 22.6 | 46.3 | −₹52.14 | −₹2.64 lakh |

Halving the stores in Hyderabad and Gurugram would not break even even if no order were lost. One store per city would, if about 52% of orders survive.

**3. Free delivery costs more than it brings.** In a randomised test, night orders rose 14.9% on average, but the lift fell from 37% in week 1 to zero in week 8. Night contribution per customer, before store cost, fell ₹12.48 (31%), about ₹2.6 lakh over 8 weeks for the group that got the offer.

### Risks

- **Lost demand:** how many customers follow to a single store is unknown. That is why this is a test.
- **Delivery time and rider cost:** longer trips could worsen both. Neither is modelled, and one store may not have the capacity.
- **Habit:** this analysis does not show whether night delivery raises a customer's daytime ordering.
- **Short history:** 8 weeks of night data. Refunds, left out above, would make the loss slightly worse (−₹24.36 per order if the lost margin is charged).

---

## 2. Data quality (M1)

340,249 raw order rows became **335,647 clean orders**: 316,981 delivered, 8,661 cancelled, 10,005 refunded. Raw files are never changed. Rules are in `sql/10_clean.sql`; `scripts/build.py` rebuilds the data and runs 50 checks.

| Issue | Rows affected | Fix | Before → after |
|---|---:|---|---|
| Identical duplicate rows | 1,133 | Remove | 340,249 → 339,116 |
| Same `order_id` again (other city spelling, or `app` and `legacy_pos` copies) | 2,569 | Keep one per `order_id`, preferring `app` | 339,116 → 336,547 |
| Test orders (customer `C_TEST_QA`, ₹1 GMV) | 900 (917 raw) | Exclude | 336,547 → 335,647 |
| City spellings | 13 spellings | Map to 4 cities | 13 → 4 values; 0 mismatches with the store's city |
| Timestamps: `legacy_pos` in UTC, `app` in IST | 102,224 raw UTC rows | Add 5:30 to UTC rows | 10,194 clean rows move to the next date; night delivered since launch 29,343 (23,876 if unconverted) |
| Refunds as negative rows | 10,005 | Link each `-R` row to its original order; take night and launch flags from the original | Refund rate since launch: night 2.72%, day 1.81% (3.71% and 1.66% by the refund's own time) |
| Missing delivery minutes | 18,921 raw | None needed: all are cancelled or refunded | 0 missing on delivered orders |
| Blank promo code | Rows with no discount | Store as empty | No count change |

Full notes: [cleaning log](https://github.com/NishanthSreeVamsi/zippto-night-owl-ai/blob/main/docs/cleaning_log.md).

## 3. Unit economics (M2)

Delivered orders since launch (28 Sep 2026). Net revenue = 22% × (GMV − discount) + delivery fee. Rider cost is by IST hour, packaging ₹7. The ₹2,300 night store cost is shared over that store's delivered night orders for that night (16 stores × 56 nights = ₹20,60,800). Reproduce with `scripts/m2_unit_economics.py`.

| Per order | Night | Day |
|---|---:|---:|
| Orders | 29,343 | 144,383 |
| GMV | ₹475.08 | ₹575.30 |
| Net revenue | ₹113.71 | ₹138.99 |
| Rider | −₹58.00 | −₹34.81 |
| Packaging | −₹7.00 | −₹7.00 |
| Night store | −₹70.23 | ₹0.00 |
| **Contribution margin** | **−₹21.52** | **₹97.17** |

**Margin per order by city and hour band (₹)**

| City | 00–04 | 04–08 | 08–12 | 12–16 | 16–20 | 20–24 |
|---|---:|---:|---:|---:|---:|---:|
| Bengaluru | −1.77 | 100.88 | 97.19 | 99.62 | 96.97 | 94.44 |
| Gurugram | −50.65 | 95.82 | 98.52 | 98.96 | 98.29 | 95.43 |
| Hyderabad | −52.14 | 99.90 | 96.47 | 98.05 | 97.89 | 95.72 |
| Mumbai | −9.41 | 96.56 | 97.80 | 98.52 | 97.32 | 95.52 |

**Conclusion:** night orders are not margin-positive in any city; every other hour band is. Only one of 16 night stores made money (Bengaluru SBEN01, ₹637). All 224 store-nights in Gurugram and in Hyderabad were below break-even.

## 4. The 12 questions (M3)

All 12 business questions answered on my cleaned SQL Server tables (`zippto_night_owl`), each with the query that produced it. The same queries run as one script in [`queries/all_12_queries.sql`](https://github.com/NishanthSreeVamsi/zippto-night-owl-ai/blob/main/queries/all_12_queries.sql).

### How to read this

- **Cleaned table:** every query except Q10 and Q11 runs on `CLEAN.ORDERS`, built from raw `dbo.orders` by [`sql/tsql/clean_orders.sql`](https://github.com/NishanthSreeVamsi/zippto-night-owl-ai/blob/main/sql/tsql/clean_orders.sql) (setup: `sql/tsql/00_create_raw_tables.sql`, import: `sql/tsql/01_import_raw.sql`). The equivalent DuckDB pipeline is [`sql/10_clean.sql`](https://github.com/NishanthSreeVamsi/zippto-night-owl-ai/blob/main/sql/10_clean.sql) (`orders_clean`, rebuilt and asserted by `scripts/build.py`, 50/50 checks pass). Cleaning notes: [`docs/cleaning_log.md`](https://github.com/NishanthSreeVamsi/zippto-night-owl-ai/blob/main/docs/cleaning_log.md).
- **Raw vs clean counts:** 340,249 raw rows → 336,547 distinct `order_id`s → 335,647 clean orders = **316,981 delivered** + 8,661 cancelled + 10,005 refunded. Q10 and Q11 deliberately query raw `dbo.orders` because they ask about raw rows.
- **Cost tables:** `dbo.cost_sheet` and `dbo.cost_rider_by_hour` (imported unchanged from the raw files).
- **Global definitions from [questions.md](https://github.com/NishanthSreeVamsi/zippto-night-owl-ai/blob/main/docs/questions.md):** night = 00:00–04:00 IST (`is_night`); since launch = on/after 28 Sep 2026 00:00 IST (`is_since_launch`); answer on cleaned data, delivered orders only; refunds are separate negative rows linked to their original delivered order via `original_order_id` (and inherit the original's `is_night` / `is_since_launch`).

#### Derived columns used in the queries

| Column | Definition | Defined in |
|---|---|---|
| `CREATED_AT_IST` | IST timestamp: `app` rows unchanged (naive IST); `legacy_pos` ISO UTC rows converted +05:30 | `sql/10_clean.sql`, `sql/tsql/clean_orders.sql` |
| `ist_date`, `ist_hour` | Date and hour of `CREATED_AT_IST` | same |
| `is_night` | 1 when `ist_hour` is 0–3 (00:00–03:59 IST); refunds inherit the original order's flag | same |
| `is_since_launch` | 1 when `CREATED_AT_IST >= 2026-09-28 00:00 IST`; refunds inherit the original order's flag | same |
| `original_order_id` | On `REFUNDED` rows: `LEFT(order_id, LEN(order_id) - 2)` (the refund `order_id` is the original ID + `-R`); NULL otherwise | same |

### Answer table

| # | Question | Answer | Query |
|---|---|---|---|
| 1 | How many **delivered orders** are there after cleaning (all 16 weeks)? | **316,981** delivered orders (of 335,647 clean orders) | Q1 SQL below |
| 2 | What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities. | **1. Bengaluru ₹3,21,23,771.74 · 2. Mumbai ₹2,91,64,027.49 · 3. Gurugram ₹1,70,17,372.66 · 4. Hyderabad ₹1,68,15,852.52** (total ₹9,51,21,024.41) | Q2 SQL below |
| 3 | What **share of orders** since launch are night orders (%)? | **16.89%** (29,343 of 173,726 delivered orders since launch) | Q3 SQL below |
| 4 | What is the **average order value** (GMV) of night orders and of day orders since launch? | **Night ₹475.08 · Day ₹575.30** | Q4 SQL below |
| 5 | What is the **on-time %** (delivered within the promised minutes) for night and for day orders since launch? | **Night 80.31% · Day 66.58%** | Q5 SQL below |
| 6 | What is the **contribution margin per order** for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)? | **Night −₹21.52 per order · Day ₹97.17 per order** (all 896 store-nights have orders; refunds excluded — see Q6 notes) | Q6 SQL below |
| 7 | Which **city** has the most negative contribution margin per night order? | **Hyderabad: −₹52.14 per night order** (Gurugram −₹50.65 · Mumbai −₹9.41 · Bengaluru −₹1.77) | Q7 SQL below |
| 8 | What is the **night repeat rate**: of customers with at least one night order since launch, what % placed 2 or more? | **85.72%** (7,687 of 8,968 customers with ≥1 delivered night order since launch) | Q8 SQL below |
| 9 | What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch? | **Night 2.72% · Day 1.81%** | Q9 SQL below |
| 10 | How many **duplicate order rows** did you remove? | **3,702** (of 340,249 raw rows; 1,133 identical rows + 2,569 extra rows on `order_id`) | Q10 SQL below |
| 11 | How many **raw rows** have timestamps stamped in UTC? | **102,224** (`source_system = 'legacy_pos'`; all are ISO `Z` timestamps) | Q11 SQL below |
| 12 | Experiment: how many **night orders per assigned user** did the free-delivery group and the control group place since launch, and what is the % lift? | **free_delivery 0.7467 · control 0.6501 · lift +14.855%** (15,754 / 21,098 vs 13,589 / 20,902; delivered-only ITT — see Q12 notes) | Q12 SQL below |

### Answer notes

#### Q2 — net GMV by city

| Rank | City | Delivered GMV | Refunds (negative rows) | Net GMV |
|---:|---|---:|---:|---:|
| 1 | Bengaluru | ₹3,27,68,928.70 | −₹6,45,156.96 | **₹3,21,23,771.74** |
| 2 | Mumbai | ₹2,97,50,190.00 | −₹5,86,162.51 | **₹2,91,64,027.49** |
| 3 | Gurugram | ₹1,73,51,666.92 | −₹3,34,294.26 | **₹1,70,17,372.66** |
| 4 | Hyderabad | ₹1,71,33,019.82 | −₹3,17,167.30 | **₹1,68,15,852.52** |
| | **Total** | **₹9,70,03,805.44** | **−₹18,82,781.03** | **₹9,51,21,024.41** |

Net GMV adds the negative refund rows to delivered GMV for each city (refund rows inherit the original order's city).

#### Q6 notes — margin, store cost and refund assumption

Per delivered order, since launch (net revenue = 22% of (GMV − discount) + delivery fee):

| Per delivered order | Night | Day |
|---|---:|---:|
| Orders | 29,343 | 144,383 |
| Net revenue | ₹113.71 | ₹138.99 |
| − Rider cost (by IST hour) | ₹58.00 | ₹34.81 |
| − Packaging | ₹7.00 | ₹7.00 |
| − Night store cost | ₹70.23 | ₹0.00 |
| **Contribution margin** | **−₹21.52** | **₹97.17** |
| Total contribution | −₹6,31,513.43 | ₹1,40,30,313.76 |

- **Store cost:** ₹2,300 per night-enabled store per night since launch = 16 stores × 56 nights = 896 store-nights = **₹20,60,800**, spread over that store-night's delivered night orders. Every one of the 896 store-nights has 10–66 delivered night orders, so there are no empty store-nights to allocate and the cost sums back to the full pool. Day orders carry ₹0.
- **Refund assumption (Q6 and Q7):** refunds are excluded because the global rule is delivered orders only. If refunded night orders were also charged, the night margin would still be negative: charging **22% lost goods margin** on refunded night GMV (₹3,78,998.28) gives **−₹24.36 per night order**; charging the **full refunded GMV** gives **−₹34.44 per night order**. (Day: ₹94.88 and ₹86.76 respectively.)

#### Q7 — city night margin detail

| City | Night orders | Net revenue | Rider | Packaging | Night store cost | Contribution | CM / night order |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Hyderabad** | 5,061 | ₹5,80,268.83 | ₹2,93,538 | ₹35,427 | ₹5,15,200 | −₹2,63,896.17 | **−₹52.14** |
| Gurugram | 5,239 | ₹5,90,355.05 | ₹3,03,862 | ₹36,673 | ₹5,15,200 | −₹2,65,379.95 | −₹50.65 |
| Mumbai | 8,973 | ₹10,14,023.42 | ₹5,20,434 | ₹62,811 | ₹5,15,200 | −₹84,421.58 | −₹9.41 |
| Bengaluru | 10,070 | ₹11,51,934.28 | ₹5,84,060 | ₹70,490 | ₹5,15,200 | −₹17,815.72 | −₹1.77 |

Each city has 4 night-enabled stores × 56 nights = 224 store-nights × ₹2,300 = ₹5,15,200 store cost, all with delivered night orders. Same refund assumption as Q6.

#### Q6 / Q7 — what drives the night loss (for the CFO memo)

- Before store cost, a night order earns **₹48.71** (net revenue ₹113.71 − rider ₹58 − packaging ₹7). The loss is the fixed **₹2,300 per store-night**: break-even is **~47 night orders per store per night** (₹2,300 ÷ ₹48.71 = 47.2), while the average is **~33** (29,343 ÷ 896 = 32.75).
- Tested by city, the shortfall is concentrated: Bengaluru averages 44.96 orders/store-night against a 46.57 break-even (96 of 224 store-nights above); Mumbai 40.06 vs 47.91 (28 of 224); **Gurugram 23.39 vs 48.23 and Hyderabad 22.59 vs 46.32 (0 of 224 store-nights above break-even in either city)**.
- This points to options such as **fewer night stores** as well as stopping night delivery: as a scenario, closing the 8 night stores in Hyderabad and Gurugram removes ₹10,30,400 store cost against ₹5,01,124 pre-store contribution (a ~₹5.29 lakh improvement per 8 weeks, before any demand shift). Test by city before recommending.

#### Q12 notes — experiment readout

- **Headline (delivered orders only, intent-to-treat):** free_delivery 15,754 night orders ÷ 21,098 assigned users = **0.7467**; control 13,589 ÷ 20,902 = **0.6501**; lift = **+14.855%**. Denominator is all assigned users in each group, not only active users.
- **Sensitivity:** including cancelled night orders gives 16,451 / 21,098 vs 14,145 / 20,902 → **+15.22%**. Refund rows are not orders, so they are not counted. The delivered-only figure follows the global `questions.md` definition.
- **Where the lift sits:** users with at least one night delivered order 21.53% (4,542) vs 21.18% (4,426) (~+1.6%); night orders per night-active user 3.47 vs 3.07 (~+13.0%) — frequency, not participation. Day-order placebo lift ~+0.95%; significance is in the [experiment readout](https://github.com/NishanthSreeVamsi/zippto-night-owl-ai/blob/main/docs/experiment_readout.md).

### Queries

Every query below is the exact SQL run for its answer. Each block can be run on its own, or all 12 together with `queries/all_12_queries.sql`.

#### Q1 — Delivered orders after cleaning

```sql
-- Q1. How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(1) AS delivered_orders
FROM CLEAN.ORDERS
WHERE status = 'DELIVERED';
```

#### Q2 — Net GMV by city, ranked

```sql
-- Q2. Net GMV (GMV minus refunds) by city since launch, ranked.
;WITH cte AS (
    SELECT city, status, SUM(gmv) AS gmv
    FROM CLEAN.ORDERS
    WHERE is_since_launch = 1
      AND status IN ('DELIVERED', 'REFUNDED')
    GROUP BY city, status
),
tot AS (
    SELECT city,
           SUM(CASE WHEN status = 'DELIVERED' THEN gmv ELSE 0 END) AS delivered_gmv,
           SUM(CASE WHEN status = 'REFUNDED'  THEN gmv ELSE 0 END) AS refunded_gmv
    FROM cte
    GROUP BY city
)
SELECT city,
       delivered_gmv,
       refunded_gmv,
       CAST(delivered_gmv + refunded_gmv AS DECIMAL(18,2)) AS net_gmv,
       RANK() OVER (ORDER BY delivered_gmv + refunded_gmv DESC) AS net_gmv_rank
FROM tot
ORDER BY net_gmv DESC;
```

#### Q3 — Night share of orders

```sql
-- Q3. Share of orders since launch that are night orders (%).
SELECT
    100.0 * CAST(COUNT(CASE WHEN IS_NIGHT = 1 THEN 1 END) AS FLOAT)
        / NULLIF(COUNT(*), 0) AS NightOrderSharePct
FROM CLEAN.ORDERS
WHERE IS_SINCE_LAUNCH = 1
  AND status = 'DELIVERED';
```

#### Q4 — Average order value, night vs day

```sql
-- Q4. Average order value (GMV) of night orders and of day orders since launch.
SELECT
    AVG(CASE WHEN is_night = 1 THEN gmv END) AS NIGHT_AOV,
    AVG(CASE WHEN is_night = 0 THEN gmv END) AS DAY_AOV
FROM CLEAN.ORDERS
WHERE IS_SINCE_LAUNCH = 1
  AND status = 'DELIVERED';
```

#### Q5 — On-time %, night vs day

```sql
-- Q5. On-time % (delivered within promised minutes) for night and for day orders since launch.
SELECT
    CAST(SUM(CASE WHEN is_night = 1
              AND DELIVERED_MINUTES <= PROMISED_MINUTES
              THEN 1 ELSE 0 END) AS FLOAT)
        / SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) * 100 AS NIGHT_ONTIME_PCT,

    CAST(SUM(CASE WHEN is_night = 0
              AND DELIVERED_MINUTES <= PROMISED_MINUTES
              THEN 1 ELSE 0 END) AS FLOAT)
        / SUM(CASE WHEN is_night = 0 THEN 1 ELSE 0 END) * 100 AS DAY_ONTIME_PCT
FROM CLEAN.ORDERS
WHERE IS_SINCE_LAUNCH = 1
  AND status = 'DELIVERED';
```

#### Q6 — Contribution margin per order, night vs day

```sql
-- Q6. Contribution margin per delivered order, night vs day, since launch.
-- Net revenue = 22% of (GMV - discount) + delivery fee.
-- Contribution = net revenue - rider cost (by IST hour) - Rs 7 packaging - night store cost.
-- Night store cost: Rs 2,300 per night-enabled store per night since launch
-- (16 stores x 56 nights = 896 store-nights, Rs 20,60,800 pool), spread over
-- that store-night's delivered night orders. Every one of the 896 store-nights has
-- 10-66 delivered night orders, so there are no empty store-nights and the allocated
-- cost sums to the full Rs 20,60,800 pool.
-- Refunds are excluded (delivered orders only). Sensitivity: charging 22% lost goods
-- margin on refunded night GMV (Rs 3,78,998.28) gives -Rs 24.36/order; charging the
-- full refunded GMV gives -Rs 34.44/order. Night stays negative either way.
-- Before store cost, a night order earns Rs 48.71; the loss is the fixed Rs 2,300 per
-- store-night (break-even ~47 orders/store-night vs ~33 actual).
WITH params AS (
    SELECT CAST(gross_margin_on_goods AS DECIMAL(10,4)) AS goods_margin,
           CAST(packaging_cost_per_order AS DECIMAL(10,2)) AS packaging_cost,
           CAST(night_store_cost_per_store_per_night_inr AS DECIMAL(10,2)) AS night_store_cost
    FROM dbo.cost_sheet
),
rider AS (
    SELECT CAST(hour AS INT) AS ist_hour,
           CAST(rider_cost_per_order AS DECIMAL(10,2)) AS rider_cost
    FROM dbo.cost_rider_by_hour
),
delivered AS (
    SELECT o.order_id, o.city, o.store_id, o.ist_date, o.is_night,
           o.gmv,
           o.discount,
           o.delivery_fee,
           r.rider_cost,
           p.goods_margin, p.packaging_cost, p.night_store_cost
    FROM CLEAN.ORDERS o
    JOIN rider r ON r.ist_hour = o.ist_hour
    CROSS JOIN params p
    WHERE o.status = 'DELIVERED'
      AND o.is_since_launch = 1
),
store_night_orders AS (
    SELECT store_id, ist_date, COUNT(*) AS orders_in_store_night
    FROM delivered
    WHERE is_night = 1
    GROUP BY store_id, ist_date
),
priced AS (
    SELECT d.*,
           d.goods_margin * (d.gmv - d.discount) + d.delivery_fee AS net_revenue,
           CASE WHEN d.is_night = 1
                THEN d.night_store_cost / NULLIF(sno.orders_in_store_night, 0)
                ELSE 0 END AS night_store_cost_alloc
    FROM delivered d
    LEFT JOIN store_night_orders sno ON sno.store_id = d.store_id AND sno.ist_date = d.ist_date
)
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS band,
       COUNT(*) AS orders,
       CAST(SUM(gmv) AS DECIMAL(18,2)) AS gmv,
       CAST(SUM(discount) AS DECIMAL(18,2)) AS discount,
       CAST(SUM(delivery_fee) AS DECIMAL(18,2)) AS delivery_fee,
       CAST(SUM(net_revenue) AS DECIMAL(18,2)) AS net_revenue,
       CAST(SUM(rider_cost) AS DECIMAL(18,2)) AS rider_cost,
       CAST(SUM(packaging_cost) AS DECIMAL(18,2)) AS packaging_cost,
       CAST(SUM(night_store_cost_alloc) AS DECIMAL(18,2)) AS night_store_cost,
       CAST(SUM(net_revenue - rider_cost - packaging_cost - night_store_cost_alloc) AS DECIMAL(18,2)) AS contribution_margin,
       CAST(AVG(net_revenue) AS DECIMAL(18,4)) AS net_revenue_per_order,
       CAST(AVG(rider_cost) AS DECIMAL(18,4)) AS rider_cost_per_order,
       CAST(AVG(packaging_cost) AS DECIMAL(18,4)) AS packaging_per_order,
       CAST(AVG(night_store_cost_alloc) AS DECIMAL(18,4)) AS night_store_cost_per_order,
       CAST(AVG(net_revenue - rider_cost - packaging_cost - night_store_cost_alloc) AS DECIMAL(18,4)) AS contribution_margin_per_order
FROM priced
GROUP BY is_night
ORDER BY is_night DESC;
```

#### Q7 — City with the most negative night margin

```sql
-- Q7. City with the most negative contribution margin per night order, since launch.
-- Same margin logic and refund assumption as Q6 (refunds excluded, delivered orders only):
-- charging 22% lost goods margin on refunded night GMV gives -Rs 24.36/night order across
-- all cities; charging the full refunded GMV gives -Rs 34.44. Night stays negative either way.
-- All 224 store-nights per city (4 night-enabled stores x 56 nights) have delivered night
-- orders, so each city carries 4 x 56 x Rs 2,300 = Rs 5,15,200 night store cost.
-- Most negative ranked 1.
WITH params AS (
    SELECT CAST(gross_margin_on_goods AS DECIMAL(10,4)) AS goods_margin,
           CAST(packaging_cost_per_order AS DECIMAL(10,2)) AS packaging_cost,
           CAST(night_store_cost_per_store_per_night_inr AS DECIMAL(10,2)) AS night_store_cost
    FROM dbo.cost_sheet
),
rider AS (
    SELECT CAST(hour AS INT) AS ist_hour,
           CAST(rider_cost_per_order AS DECIMAL(10,2)) AS rider_cost
    FROM dbo.cost_rider_by_hour
),
base AS (
    SELECT o.order_id, o.city, o.store_id, o.ist_date,
           o.gmv,
           o.discount,
           o.delivery_fee,
           r.rider_cost,
           p.goods_margin, p.packaging_cost, p.night_store_cost
    FROM CLEAN.ORDERS o
    JOIN rider r ON r.ist_hour = o.ist_hour
    CROSS JOIN params p
    WHERE o.status = 'DELIVERED'
      AND o.is_since_launch = 1
      AND o.is_night = 1
),
store_night_orders AS (
    SELECT store_id, ist_date, COUNT(*) AS orders_in_store_night
    FROM base
    GROUP BY store_id, ist_date
),
priced AS (
    SELECT b.city,
           b.goods_margin * (b.gmv - b.discount) + b.delivery_fee AS net_revenue,
           b.rider_cost,
           b.packaging_cost,
           b.night_store_cost / sno.orders_in_store_night AS night_store_cost_alloc
    FROM base b
    JOIN store_night_orders sno ON sno.store_id = b.store_id AND sno.ist_date = b.ist_date
)
SELECT city,
       COUNT(*) AS night_orders,
       CAST(SUM(net_revenue) AS DECIMAL(18,2)) AS net_revenue,
       CAST(SUM(rider_cost) AS DECIMAL(18,2)) AS rider_cost,
       CAST(SUM(packaging_cost) AS DECIMAL(18,2)) AS packaging_cost,
       CAST(SUM(night_store_cost_alloc) AS DECIMAL(18,2)) AS night_store_cost,
       CAST(SUM(net_revenue - rider_cost - packaging_cost - night_store_cost_alloc) AS DECIMAL(18,2)) AS contribution_margin,
       CAST(AVG(net_revenue - rider_cost - packaging_cost - night_store_cost_alloc) AS DECIMAL(18,4)) AS contribution_margin_per_order,
       RANK() OVER (ORDER BY AVG(net_revenue - rider_cost - packaging_cost - night_store_cost_alloc) ASC) AS most_negative_rank
FROM priced
GROUP BY city
ORDER BY contribution_margin_per_order ASC;
```

#### Q8 — Night repeat rate

```sql
-- Q8. Night repeat rate (%): of customers with >= 1 delivered night order since launch,
-- what share placed 2 or more?
;WITH NIGHTORDER AS (
    SELECT
        CUSTOMER_ID, COUNT(1) AS ORDERS_PLACED
    FROM CLEAN.ORDERS
    WHERE IS_SINCE_LAUNCH = 1
      AND IS_NIGHT = 1
      AND status = 'DELIVERED'
    GROUP BY CUSTOMER_ID
)
SELECT
    SUM(CASE WHEN ORDERS_PLACED >= 1 THEN 1 ELSE 0 END) AS CUSTOMER_WITH_ATLEAST_ONE,
    SUM(CASE WHEN ORDERS_PLACED >= 2 THEN 1 ELSE 0 END) AS CUSTOMER_WITH_TWO_OR_MORE,
    100.0 * CAST(SUM(CASE WHEN ORDERS_PLACED >= 2 THEN 1 ELSE 0 END) AS FLOAT)
        / SUM(CASE WHEN ORDERS_PLACED >= 1 THEN 1 ELSE 0 END) AS NIGHT_REPEAT_RATE_PCT
FROM NIGHTORDER;
```

#### Q9 — Refund rate, night vs day

```sql
-- Q9. Refund rate (refunded GMV as % of delivered GMV) for night and day orders since launch.
-- Refund rows inherit is_night / is_since_launch from their linked original delivered order.
WITH base AS (
    SELECT
        is_night,
        SUM(CASE WHEN status = 'DELIVERED' THEN 1 ELSE 0 END) AS delivered_orders,
        SUM(CASE WHEN status = 'DELIVERED' THEN gmv ELSE 0 END) AS delivered_gmv,
        SUM(CASE WHEN status = 'REFUNDED' THEN 1 ELSE 0 END) AS refund_rows,
        SUM(CASE WHEN status = 'REFUNDED' THEN -gmv ELSE 0 END) AS refunded_gmv
    FROM CLEAN.ORDERS
    WHERE is_since_launch = 1
      AND status IN ('DELIVERED', 'REFUNDED')
    GROUP BY is_night
)
SELECT
    CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS band,
    delivered_orders,
    delivered_gmv,
    refund_rows,
    refunded_gmv,
    100.0 * refunded_gmv / NULLIF(delivered_gmv, 0) AS refund_rate_pct
FROM base
ORDER BY is_night DESC;
```

#### Q10 — Duplicate order rows removed

```sql
-- Q10. How many duplicate order rows were removed?
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
FROM dbo.orders;
```

#### Q11 — Raw rows stamped in UTC

```sql
-- Q11. How many raw rows have timestamps stamped in UTC?
SELECT COUNT(1) AS utc_timestamp_raw_rows
FROM dbo.orders
WHERE source_system = 'legacy_pos';
```

#### Q12 — Experiment: night orders per assigned user

```sql
-- Q12. Night orders per assigned user (delivered only, since launch) — free_delivery vs control, % lift.
-- Denominator = all assigned users (intent-to-treat).
-- SINCE THERE ARE NO DUPLICATE CUSTOMERS IN EXPERIMENT ASSIGNMENT
DROP TABLE IF EXISTS #TMP;

SELECT
    EXP.experiment_group, EXP.CUSTOMER_ID,
    COUNT(O.CUSTOMER_ID) AS TOTAL_ORDERS_PER_CUSTOMER,
    SUM(CASE O.IS_NIGHT WHEN 1 THEN 1 ELSE 0 END) AS NIGHT_ORDERS,
    COUNT(*) OVER (PARTITION BY EXP.experiment_group) AS GROUP_CNT,
    CAST(SUM(CASE O.IS_NIGHT WHEN 1 THEN 1 ELSE 0 END) AS FLOAT) / (COUNT(*) OVER (PARTITION BY EXP.experiment_group)) AS NIGHTORDER_PER_ASSIGNED_USER
INTO #TMP
FROM
    dbo.EXPERIMENT_ASSIGNMENT EXP
LEFT JOIN CLEAN.ORDERS O
    ON O.CUSTOMER_ID = EXP.customer_id
   AND O.status = 'DELIVERED'
   AND O.is_since_launch = 1
GROUP BY EXP.experiment_group, EXP.customer_id;

;WITH lift AS (
    SELECT
        CAST(SUM(CASE WHEN EXPERIMENT_GROUP = 'free_delivery' THEN NIGHT_ORDERS END) AS FLOAT)
            / SUM(CASE WHEN EXPERIMENT_GROUP = 'free_delivery' THEN 1 ELSE 0 END) AS FREE_DELIVERY_RATE,
        CAST(SUM(CASE WHEN EXPERIMENT_GROUP = 'control' THEN NIGHT_ORDERS END) AS FLOAT)
            / SUM(CASE WHEN EXPERIMENT_GROUP = 'control' THEN 1 ELSE 0 END) AS CONTROL_RATE
    FROM #TMP
)
SELECT FREE_DELIVERY_RATE,
       CONTROL_RATE,
       (FREE_DELIVERY_RATE - CONTROL_RATE) / CONTROL_RATE * 100 AS LIFT_PERCENT
FROM lift;
```

## 5. Experiment readout (M4)

Reproduce: `python scripts/build.py`, then `python scripts/m4_experiment.py`.

### Verdict

Free delivery raised night orders by 14.9% over 8 weeks, but the lift faded to zero by week 8 and night contribution per customer in the free group was 31% lower. The data does not support keeping the waiver as it is.

### Method

- **Unit:** customer, because customers were randomised. All assigned customers count, including those with no orders (intent-to-treat).
- **Window:** 8 weeks since launch (28 Sep to 22 Nov 2026). Delivered orders only; refunds excluded.
- **What was waived:** the ₹25 night delivery fee. Night orders paid ₹25 in control and ₹0 in free delivery. Day orders paid ₹15 in both.
- **Tests:** difference in means with Welch standard errors; AOV clustered by customer (delta method); Holm correction across 9 metrics; bootstrap check on contribution.

### Randomisation

| Check | free_delivery | control | p |
|---|---:|---:|---:|
| Customers | 21,098 | 20,902 | 0.34 (sample ratio) |
| Pre-launch orders per customer | 3.408 | 3.414 | 0.83 |
| Pre-launch GMV per customer (₹) | 1,961.78 | 1,972.91 | 0.53 |
| Active before launch | 86.8% | 85.8% | **0.002** |
| Days since signup | 253.6 | 256.6 | **0.009** |

City mix is balanced (all p > 0.18). Two checks differ slightly (standardised differences of about 0.03 or less). Adjusting for all pre-launch variables and city does not change the conclusions (see Sensitivity).

### Effects (per assigned customer, 8 weeks)

| Metric | free_delivery | control | Difference (95% CI) | Lift | p | p (Holm) |
|---|---:|---:|---|---:|---:|---:|
| Night conversion | 21.53% | 21.18% | +0.35 pts (−0.43 to +1.14) | +1.7% | 0.38 | 1.0 |
| Night orders | 0.747 | 0.650 | +0.097 (+0.067 to +0.126) | +14.9% | <0.001 | <0.001 |
| Day orders | 3.454 | 3.421 | +0.033 (−0.026 to +0.091) | +1.0% | 0.28 | 1.0 |
| All orders | 4.201 | 4.071 | +0.129 (+0.064 to +0.195) | +3.2% | <0.001 | <0.001 |
| Night AOV (₹) | 475.54 | 474.54 | +0.99 (−4.21 to +6.19) | +0.2% | 0.71 | 1.0 |
| AOV, all orders (₹) | 558.59 | 558.15 | +0.44 (−2.13 to +3.01) | +0.1% | 0.74 | 1.0 |
| Night contribution before store cost (₹) | 27.82 | 40.30 | −12.48 (−14.16 to −10.80) | −31.0% | <0.001 | <0.001 |
| Total contribution before store cost, night + day (₹) | 364.37 | 371.84 | −7.47 (−13.77 to −1.16) | −2.0% | 0.020 | 0.10 |
| Total contribution after store cost (₹) | 311.97 | 326.13 | −14.16 (−20.39 to −7.93) | −4.3% | <0.001 | <0.001 |

**Night margin bridge (per assigned customer).** −₹12.48 = −₹16.08 from lower margin on the night orders customers would have placed anyway (the waived fee), plus ₹3.60 from the extra orders. The night-only figure was added after the first pass; it isolates the orders the waiver applies to. The total (−₹7.47) is smaller because day contribution was about ₹5 higher in the free group, a difference that fits with the small, non-significant rise in day orders.

**Which margin to trust.** The store cost is fixed, so free delivery does not change what Zippto pays. Allocating it per order moves more of it onto the arm that orders more. The **before store cost** figures are the better estimate of the money lost: ₹12.48 per assigned customer on night orders over 8 weeks, or ₹7.47 counting day orders too. The night figure is strong evidence; the night + day figure is weak and does not pass the Holm correction (0.10).

### Novelty effect

Night orders per assigned customer, by week since launch:

| Week | free_delivery | control | Lift |
|---:|---:|---:|---:|
| 1 | 0.108 | 0.079 | +36.6% |
| 2 | 0.100 | 0.079 | +27.2% |
| 3 | 0.095 | 0.085 | +12.0% |
| 4 | 0.090 | 0.079 | +14.4% |
| 5 | 0.088 | 0.080 | +10.2% |
| 6 | 0.092 | 0.082 | +12.5% |
| 7 | 0.088 | 0.082 | +7.5% |
| 8 | 0.084 | 0.084 | 0.0% |

The extra orders per customer fell from +0.025 a week (weeks 1–2) to +0.003 (weeks 7–8), a change of −0.022 (95% CI −0.028 to −0.017). Control stayed roughly flat, so the decline is in the free group. The 8-week average of +14.9% overstates the lasting effect.

### Sensitivity (regression adjusted for pre-launch variables and city)

| Metric | Adjusted difference (95% CI) | p |
|---|---|---:|
| Night conversion | +0.35 pts (−0.43 to +1.14) | 0.38 |
| Night orders | +0.097 (+0.067 to +0.127) | <0.001 |
| Day orders | +0.036 (−0.009 to +0.082) | 0.12 |
| All orders | +0.133 (+0.079 to +0.187) | <0.001 |
| Night contribution before store cost (₹) | −12.49 (−14.17 to −10.81) | <0.001 |
| Total contribution before store cost (₹) | −7.13 (−12.30 to −1.95) | 0.007 |
| Total contribution after store cost (₹) | −14.07 (−19.15 to −8.99) | <0.001 |

### Could this result be wrong?

- **Imbalance:** the groups differ slightly in prior activity and signup age. Adjustment did not change the direction or size of the effects.
- **Short window:** 8 weeks cannot show a long-term habit. The downward trend points against one, but it is only 8 points.
- **Shared stores and riders:** both arms use the same capacity, so one group's orders could affect the other's delivery experience. Not tested.
- **Calendar effects:** festivals or paydays hit both arms, but could change how much the waiver matters in a given week.
- **Not analysed:** effects by city or customer segment.

## 6. Dashboard (M5)

[zippto-night-owl-ai.streamlit.app](https://zippto-night-owl-ai.streamlit.app) shows orders, GMV, AOV, margin per order, repeat rate and on-time %, filtered by city, hour band, week and experiment group, with drill-down from city to store, day and order. If it says it is asleep, click the button to wake it.

## 7. AI judgment (M7)

**Where AI helped.** Profiling the files, porting my SQL Server cleaning to DuckDB, writing the Q6, Q7 and Q9 queries, the experiment analysis, the dashboard code, and drafting this report.

**How I checked it.** The same answers computed in SQL Server and DuckDB; 50 build checks; a script that compares dashboard numbers with the 12 answers; a second AI assistant used to review the first's work and my own.

**One place it was wrong.** The AI treated refund rows as separate orders. Every refund's `order_id` is the original ID plus `-R`, stamped 6 hours later, so night refunds were counted by the wrong time. Linking them changed the refund rate from 3.71% night and 1.66% day to **2.72% and 1.81%**.

**Also caught.** My own Q5 query compared delivery minutes as text (52.00% night, 0.00% day); AI review found it and casting to numbers gave 80.31% and 66.58%. An AI draft also charged night store cost to day orders (₹55.29 instead of ₹97.17).

Full log: [AI usage log](https://github.com/NishanthSreeVamsi/zippto-night-owl-ai/blob/main/docs/ai_log.md).

## 8. Bonus analysis

### Do night users order more during the day too?

No. Night users are customers with a delivered night order since launch; the set is limited to customers signed up before the data starts.

| Delivered day orders per customer per week | Night users | Everyone else |
|---|---:|---:|
| Before launch (weeks 1-8) | 0.432 | 0.425 |
| After launch (weeks 9-16) | 0.430 | 0.430 |

The change for night users against everyone else is -0.007 (95% interval -0.014 to +0.001), so there is no clear difference. The same comparison run wholly before launch shows no gap (+0.002, -0.009 to +0.012). Night orders do not appear to replace day orders, and do not bring more of them.

This is an association: customers chose to order at night. Two other versions that filtered customers by later activity showed night users ordering less by day; one also showed a gap before launch, so both were rejected. This comparison was chosen after seeing that. In the randomised experiment, free delivery did not clearly change day orders either (+0.033 per customer over 8 weeks, -0.026 to +0.091).

Query and method: [bonus_day_orders.py](https://github.com/NishanthSreeVamsi/zippto-night-owl-ai/blob/main/scripts/bonus_day_orders.py).

### 4-week night demand forecast (from 23 November 2026)

| City | Night orders per week | Range | Per store per night |
|---|---:|---:|---:|
| Bengaluru | 1,223 | 1,148 to 1,282 | 43.7 |
| Mumbai | 1,111 | 1,043 to 1,164 | 39.7 |
| Gurugram | 619 | 581 to 649 | 22.1 |
| Hyderabad | 585 | 549 to 613 | 20.9 |
| **All** | **3,538** (14,152 over 4 weeks) | | |

The method repeats last week's figure. It had the smallest error when forecasting past weeks (3.0%, against 3.9% for a 4-week mean and 7.9% for a trend line). The range is where about 90% of those past errors fell, and rests on only 8 weeks of history. Weekly orders fell about 10% over the 8 weeks, so a flat forecast may be too high. Every city stays below its break-even of about 46 to 48 orders per store per night.

Code: [bonus_forecast.py](https://github.com/NishanthSreeVamsi/zippto-night-owl-ai/blob/main/scripts/bonus_forecast.py).
