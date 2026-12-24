-- Zippto Night Owl — all 12 question queries
-- SQL Server / SSMS, database zippto_night_owl.
-- Run top to bottom; each block returns one result set for its question.
-- Cleaned data: delivered orders only; since launch = on/after 28 Sep 2026 00:00 IST.
-- Night = 00:00-04:00 IST.

SET NOCOUNT ON;
GO

-- Q1. How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(1) AS delivered_orders
FROM CLEAN.ORDERS
WHERE status = 'DELIVERED';
GO

-- Q2. Net GMV (GMV minus refunds) by city since launch, ranked.
;WITH cte AS (
    SELECT city, status, SUM(CAST(gmv AS DECIMAL(18,2))) AS gmv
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
GO

-- Q3. Share of orders since launch that are night orders (%).
SELECT
    100.0 * CAST(COUNT(CASE WHEN IS_NIGHT = 1 THEN 1 END) AS FLOAT)
        / NULLIF(COUNT(*), 0) AS NightOrderSharePct
FROM CLEAN.ORDERS
WHERE IS_SINCE_LAUNCH = 1
  AND status = 'DELIVERED';
GO

-- Q4. Average order value (GMV) of night orders and of day orders since launch.
SELECT
    CAST(SUM(CASE WHEN is_night = 1
        THEN CAST(gmv AS FLOAT) END) AS FLOAT)
        / SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS NIGHT_AOV,

    CAST(SUM(CASE WHEN is_night = 0
        THEN CAST(gmv AS FLOAT) END) AS FLOAT)
        / SUM(CASE WHEN is_night = 0 THEN 1 ELSE 0 END) AS DAY_AOV
FROM CLEAN.ORDERS
WHERE IS_SINCE_LAUNCH = 1
  AND status = 'DELIVERED';
GO

-- Q5. On-time % (delivered within promised minutes) for night and for day orders since launch.
-- delivered_minutes / promised_minutes are VARCHAR in CLEAN.ORDERS, so cast before comparing.
SELECT
    CAST(SUM(CASE WHEN is_night = 1
              AND CAST(DELIVERED_MINUTES AS DECIMAL(10,2)) <= CAST(PROMISED_MINUTES AS DECIMAL(10,2))
              THEN 1 ELSE 0 END) AS FLOAT)
        / SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) * 100 AS NIGHT_ONTIME_PCT,

    CAST(SUM(CASE WHEN is_night = 0
              AND CAST(DELIVERED_MINUTES AS DECIMAL(10,2)) <= CAST(PROMISED_MINUTES AS DECIMAL(10,2))
              THEN 1 ELSE 0 END) AS FLOAT)
        / SUM(CASE WHEN is_night = 0 THEN 1 ELSE 0 END) * 100 AS DAY_ONTIME_PCT
FROM CLEAN.ORDERS
WHERE IS_SINCE_LAUNCH = 1
  AND status = 'DELIVERED';
GO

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
           CAST(o.gmv AS DECIMAL(18,2)) AS gmv,
           CAST(o.discount AS DECIMAL(18,2)) AS discount,
           CAST(o.delivery_fee AS DECIMAL(18,2)) AS delivery_fee,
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
GO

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
           CAST(o.gmv AS DECIMAL(18,2)) AS gmv,
           CAST(o.discount AS DECIMAL(18,2)) AS discount,
           CAST(o.delivery_fee AS DECIMAL(18,2)) AS delivery_fee,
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
GO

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
GO

-- Q9. Refund rate (refunded GMV as % of delivered GMV) for night and day orders since launch.
-- Refund rows inherit is_night / is_since_launch from their linked original delivered order.
WITH base AS (
    SELECT
        is_night,
        SUM(CASE WHEN status = 'DELIVERED' THEN 1 ELSE 0 END) AS delivered_orders,
        SUM(CASE WHEN status = 'DELIVERED' THEN CAST(gmv AS DECIMAL(18,2)) ELSE 0 END) AS delivered_gmv,
        SUM(CASE WHEN status = 'REFUNDED' THEN 1 ELSE 0 END) AS refund_rows,
        SUM(CASE WHEN status = 'REFUNDED' THEN -CAST(gmv AS DECIMAL(18,2)) ELSE 0 END) AS refunded_gmv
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
GO

-- Q10. How many duplicate order rows were removed?
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
FROM dbo.orders;
GO

-- Q11. How many raw rows have timestamps stamped in UTC?
SELECT COUNT(1) AS utc_timestamp_raw_rows
FROM dbo.orders
WHERE source_system = 'legacy_pos';
GO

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
GO
