-- Layer 1: cleaning (raw views -> orders_clean / orders_delivered).
--
-- Ported from my SSMS cleaning script. My comments are kept verbatim; notes
-- added for the DuckDB version are marked "Port note".
--
-- Grain: one row per order_id, non-test orders, with created_at in IST.
-- Refund rows keep their own order_id (original id + '-R') and link back to the
-- delivered order through original_order_id. Their is_night and is_since_launch
-- flags come from the original order; created_at_ist / ist_date / ist_hour stay
-- the refund row's own timestamp.
-- Raw views (sql/00_sources.sql) are never modified.
--
-- Stage counts (asserted by scripts/build.py):
--   raw_orders                 340,249
--   stg_orders_exact_dedup     339,116   (-1,133 rows identical on all 15 columns)
--   stg_orders_typed           339,116   (city mapped, timestamps -> IST, typed)
--   stg_orders_deduped         336,547   (-2,569 rows on order_id; app preferred)
--   stg_orders_linked          335,647   (-900 test orders; refunds linked to delivered orders)
--   orders_clean               335,647   (materialized typed table)
--   orders_delivered           316,981   (status = 'DELIVERED')
--
-- Run from the repo root after sql/00_sources.sql, or run scripts/build.py
-- which executes both files and asserts every row count.

-- DROP BYTE IDENTICAL ROWS AND STORE NON DUPLICATES
CREATE OR REPLACE VIEW stg_orders_exact_dedup AS
SELECT DISTINCT *
FROM raw_orders;

CREATE OR REPLACE VIEW stg_orders_typed AS
SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,

    /*

    Bangalore
    Bengaluru
    BLR
    THESE THREE CAN BE COMBINED TO Bengaluru TO BE CONSISTENT WITH CITY IN CUSTOMERS

    Bombay
    Mumbai
    CAN BE MAPPED TO Mumbai

    Gurgaon
    Gurugram
    CAN BE MAPPED TO Gurugram

    Hyd
    Hyderabad
    CAN BE MAPPED TO Hyderabad


    THESE MAPPINGS ARE FINALISED TO BE CONSISTENT WITH CITY VALUES PRESENT IN CUSTOMERS, STORES, RIDERS TABLE VALUES
    */
    -- standardize city names
    -- Port note: all 9 normalised inputs are listed so the 4 lowercase
    -- canonical spellings are also mapped, not just the aliases.
    CASE LOWER(TRIM(city))
        WHEN 'bengaluru' THEN 'Bengaluru'
        WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr'       THEN 'Bengaluru'
        WHEN 'mumbai'    THEN 'Mumbai'
        WHEN 'bombay'    THEN 'Mumbai'
        WHEN 'gurugram'  THEN 'Gurugram'
        WHEN 'gurgaon'   THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd'       THEN 'Hyderabad'
        ELSE NULL
    END AS city,

    -- standardize the time zone to ist
    -- as per desc, we need to check night time 00 to 04 am IST, so conversion needed for UTC to IST for simple comparision and filtering
    -- Port note: app is already naive IST; legacy_pos is ISO UTC ('...Z').
    -- India has no DST, so legacy_pos -> IST is a fixed +05:30.
    CASE source_system
        WHEN 'legacy_pos' THEN TRY_STRPTIME(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
        WHEN 'app'        THEN TRY_STRPTIME(created_at, '%Y-%m-%d %H:%M:%S')
    END AS created_at_ist,

    source_system,

    -- STATUS IS CLEAN
    status,

    TRY_CAST(gmv AS DECIMAL(18, 2)) AS gmv,
    TRY_CAST(discount AS DECIMAL(18, 2)) AS discount,
    TRY_CAST(delivery_fee AS DECIMAL(18, 2)) AS delivery_fee,
    NULLIF(TRIM(promo_code), '') AS promo_code,
    TRY_CAST(promised_minutes AS SMALLINT) AS promised_minutes,
    TRY_CAST(delivered_minutes AS DECIMAL(5, 1)) AS delivered_minutes,
    TRY_CAST(is_test AS BOOLEAN) AS is_test,

    -- kept only in staging so conversion can be audited against the raw value
    created_at AS created_at_raw
FROM stg_orders_exact_dedup;

-- AFTER MAPPING AND CLEANING THE DATA, USE THIS TO FIND DUPLICATES AND WE CAN REMOVE THEM USING ROW NUMBER OR ANY ALT
CREATE OR REPLACE VIEW stg_orders_deduped AS
SELECT * EXCLUDE (rn)
FROM (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            -- Port note: for the 1,547 app + legacy_pos pairs, keep the app row.
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END,
                     created_at_ist,
                     city,
                     status,
                     gmv
        ) AS rn
    FROM stg_orders_typed
)
WHERE rn = 1;

-- Refunds: every REFUNDED order_id is the original order_id plus '-R'.
-- Link each refund to its delivered original order and attribute the
-- night/launch flags to the original order's timestamp.
-- Port note: all 10,005 refunds match exactly one delivered order with the same
-- customer, store, rider and city; each refund is stamped exactly 6 hours later.
CREATE OR REPLACE VIEW stg_orders_linked AS
SELECT
    o.*,
    CASE
        WHEN o.status = 'REFUNDED' THEN LEFT(o.order_id, LENGTH(o.order_id) - 2)
    END AS original_order_id,
    CASE
        WHEN o.status = 'REFUNDED' THEN orig.created_at_ist
        ELSE o.created_at_ist
    END AS attributed_at_ist
FROM stg_orders_deduped o
LEFT JOIN stg_orders_deduped orig
    ON o.status = 'REFUNDED'
   AND orig.status = 'DELIVERED'
   AND orig.is_test = FALSE
   AND orig.order_id = LEFT(o.order_id, LENGTH(o.order_id) - 2)
WHERE o.is_test = FALSE;

DROP VIEW IF EXISTS orders_delivered;
DROP TABLE IF EXISTS orders_clean;

CREATE TABLE orders_clean (
    order_id          VARCHAR PRIMARY KEY,
    original_order_id VARCHAR,
    customer_id       VARCHAR      NOT NULL,
    store_id          VARCHAR      NOT NULL,
    rider_id          VARCHAR      NOT NULL,
    city              VARCHAR      NOT NULL
                      CHECK (city IN ('Bengaluru', 'Gurugram', 'Hyderabad', 'Mumbai')),
    created_at_ist    TIMESTAMP    NOT NULL,
    ist_date          DATE         NOT NULL,
    ist_hour          TINYINT      NOT NULL,
    is_night          BOOLEAN      NOT NULL,
    is_since_launch   BOOLEAN      NOT NULL,
    source_system     VARCHAR      NOT NULL
                      CHECK (source_system IN ('app', 'legacy_pos')),
    status            VARCHAR      NOT NULL
                      CHECK (status IN ('DELIVERED', 'CANCELLED', 'REFUNDED')),
    gmv               DECIMAL(18, 2) NOT NULL,
    discount          DECIMAL(18, 2) NOT NULL,
    delivery_fee      DECIMAL(18, 2) NOT NULL,
    promo_code        VARCHAR,
    promised_minutes  SMALLINT     NOT NULL,
    delivered_minutes DECIMAL(5, 1)
);

INSERT INTO orders_clean (
    order_id, original_order_id, customer_id, store_id, rider_id, city,
    created_at_ist, ist_date, ist_hour, is_night, is_since_launch,
    source_system, status, gmv, discount, delivery_fee, promo_code,
    promised_minutes, delivered_minutes
)
SELECT
    order_id,
    original_order_id,
    customer_id,
    store_id,
    rider_id,
    city,
    created_at_ist,
    CAST(created_at_ist AS DATE) AS ist_date,
    CAST(EXTRACT(hour FROM created_at_ist) AS TINYINT) AS ist_hour,
    EXTRACT(hour FROM attributed_at_ist) IN (0, 1, 2, 3) AS is_night,
    attributed_at_ist >= TIMESTAMP '2026-09-28 00:00:00' AS is_since_launch,
    source_system,
    status,
    gmv,
    discount,
    delivery_fee,
    promo_code,
    promised_minutes,
    delivered_minutes
FROM stg_orders_linked;

-- Answer base for the 12 business questions: delivered, non-test orders.
CREATE OR REPLACE VIEW orders_delivered AS
SELECT *
FROM orders_clean
WHERE status = 'DELIVERED';
