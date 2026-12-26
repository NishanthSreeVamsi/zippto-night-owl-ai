-- My T-SQL cleaning script (SQL Server, database zippto_night_owl), later extended
-- with AI help: refund linking, derived date/night columns and headline checks.
-- sql/10_clean.sql is the DuckDB version of the same rules.
-- Needs the raw CSVs imported as dbo tables and a CLEAN schema to exist
-- (see 00_create_raw_tables.sql and 01_import_raw.sql in this folder).


DROP TABLE IF EXISTS #TMP_ORDERS

-- Port note: SQL Server's default case-insensitive collation treats values that
-- differ only by letter case or trailing spaces as equal, so this step keeps
-- 338,727 rows here vs 339,116 in DuckDB. Those extra rows share an order_id
-- and are removed next, so the final CLEAN.ORDERS table has the same 335,647 rows.

-- DROP BYTE IDENTICAL ROWS AND STORE NON DUPLICATES
;WITH CTE AS (
SELECT * , ROW_NUMBER ()
OVER (
PARTITION BY
order_id
,customer_id
,store_id
,rider_id
,city
,created_at
,source_system
,status
,gmv
,discount
,delivery_fee
,promo_code
,promised_minutes
,delivered_minutes
,is_test
ORDER BY (SELECT NULL)
) AS RN
FROM ORDERS
)

SELECT * INTO #TMP_ORDERS  FROM CTE WHERE RN = 1


-- standardize city names

UPDATE  TMP
SET TMP.city =
 CASE
LOWER(TRIM(CITY))
WHEN 'bangalore' THEN 'Bengaluru'
WHEN 'blr' THEN 'Bengaluru'
WHEN 'bombay' THEN 'Mumbai'
WHEN 'gurgaon' THEN 'Gurugram'
WHEN 'hyd' THEN 'Hyderabad'
WHEN 'bengaluru' THEN 'Bengaluru'
WHEN 'mumbai' THEN 'Mumbai'
WHEN 'gurugram' THEN 'Gurugram'
WHEN 'hyderabad' THEN 'Hyderabad'
ELSE TRIM(CITY) end
FROM
#TMP_ORDERS TMP

-- standardize the time zone to ist

ALTER TABLE #TMP_ORDERS ADD  CREATED_AT_IST VARCHAR(100);

UPDATE TMP
SET TMP.CREATED_AT_IST =
    CASE
        WHEN source_system = 'legacy_pos'
            THEN CAST(
                (TRY_CONVERT(DATETIME2(0), created_at) AT TIME ZONE 'UTC')
                AT TIME ZONE 'India Standard Time' AS DATETIME2(0)
            )
        WHEN source_system = 'app'
            THEN TRY_CONVERT(DATETIME2(0), created_at)
    END
FROM #TMP_ORDERS TMP;



ALTER TABLE #TMP_ORDERS DROP COLUMN RN

DROP TABLE IF EXISTS #ORDERS

;WITH FINAL AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END,
                        created_at_ist
           ) AS RN2
    FROM #TMP_ORDERS
)
SELECT * INTO #ORDERS
FROM FINAL
WHERE RN2 = 1;

ALTER TABLE #ORDERS DROP COLUMN RN2

DELETE FROM #ORDERS WHERE  is_test = 'True'

-- Refund link: every REFUNDED order_id is the original order_id plus '-R'.
-- Link each refund to its delivered original order. is_night and is_since_launch
-- come from the original order; created_at_ist stays the row's event time.
ALTER TABLE #ORDERS ADD original_order_id VARCHAR(100) NULL;
ALTER TABLE #ORDERS ADD attributed_at_ist DATETIME2(0) NULL;
ALTER TABLE #ORDERS ADD ist_date DATE NULL;
ALTER TABLE #ORDERS ADD ist_hour TINYINT NULL;
ALTER TABLE #ORDERS ADD is_night BIT NULL;
ALTER TABLE #ORDERS ADD is_since_launch BIT NULL;

UPDATE #ORDERS
SET original_order_id =
    CASE WHEN status = 'REFUNDED' THEN LEFT(order_id, LEN(order_id) - 2) END;

UPDATE r
SET r.attributed_at_ist =
    CASE
        WHEN r.status = 'REFUNDED' THEN TRY_CONVERT(DATETIME2(0), d.CREATED_AT_IST)
        ELSE TRY_CONVERT(DATETIME2(0), r.CREATED_AT_IST)
    END
FROM #ORDERS r
LEFT JOIN #ORDERS d
    ON r.status = 'REFUNDED'
   AND d.status = 'DELIVERED'
   AND d.order_id = LEFT(r.order_id, LEN(r.order_id) - 2);

IF EXISTS (SELECT 1 FROM #ORDERS WHERE attributed_at_ist IS NULL)
BEGIN
    ;THROW 50001, 'Cleaning check failed: missing attributed_at_ist (bad timestamp or unmatched refund).', 1;
END;

UPDATE #ORDERS
SET ist_date        = CAST(TRY_CONVERT(DATETIME2(0), CREATED_AT_IST) AS DATE),
    ist_hour        = CAST(DATEPART(HOUR, TRY_CONVERT(DATETIME2(0), CREATED_AT_IST)) AS TINYINT),
    is_night        = CAST(CASE WHEN DATEPART(HOUR, attributed_at_ist) IN (0, 1, 2, 3) THEN 1 ELSE 0 END AS BIT),
    is_since_launch = CAST(CASE WHEN attributed_at_ist >= '2026-09-28T00:00:00' THEN 1 ELSE 0 END AS BIT);

ALTER TABLE #ORDERS DROP COLUMN attributed_at_ist;

DROP TABLE IF EXISTS CLEAN.ORDERS

-- Typed table: values are converted once here, so queries need no casts on these
-- columns. The primary key matches DuckDB's orders_clean.
CREATE TABLE CLEAN.ORDERS (
    order_id          VARCHAR(100)  NOT NULL PRIMARY KEY,
    customer_id       VARCHAR(100)  NOT NULL,
    store_id          VARCHAR(100)  NOT NULL,
    rider_id          VARCHAR(100)  NULL,
    city              VARCHAR(50)   NOT NULL,
    created_at        VARCHAR(100)  NOT NULL,  -- raw text, kept for audit
    source_system     VARCHAR(20)   NOT NULL,
    status            VARCHAR(20)   NOT NULL,
    gmv               DECIMAL(12,2) NOT NULL,
    discount          DECIMAL(12,2) NULL,
    delivery_fee      DECIMAL(12,2) NULL,
    promo_code        VARCHAR(100)  NULL,
    promised_minutes  INT           NULL,
    delivered_minutes DECIMAL(5,1)  NULL,
    is_test           BIT           NULL,
    CREATED_AT_IST    DATETIME2(0)  NOT NULL,
    original_order_id VARCHAR(100)  NULL,
    ist_date          DATE          NULL,
    ist_hour          TINYINT       NULL,
    is_night          BIT           NULL,
    is_since_launch   BIT           NULL
);

INSERT INTO CLEAN.ORDERS (
    order_id, customer_id, store_id, rider_id, city, created_at, source_system,
    status, gmv, discount, delivery_fee, promo_code, promised_minutes,
    delivered_minutes, is_test, CREATED_AT_IST, original_order_id,
    ist_date, ist_hour, is_night, is_since_launch)
SELECT
    order_id, customer_id, store_id, rider_id, city, created_at, source_system,
    status, gmv, discount, delivery_fee, promo_code, promised_minutes,
    delivered_minutes, is_test, CREATED_AT_IST, original_order_id,
    ist_date, ist_hour, is_night, is_since_launch
FROM #ORDERS;
GO

-- Headline checks, matching scripts/build.py.
IF (SELECT COUNT(*) FROM CLEAN.ORDERS) <> 335647
BEGIN
    ;THROW 50001, 'Check failed: CLEAN.ORDERS row count', 1;
END;
IF (SELECT COUNT(*) FROM CLEAN.ORDERS WHERE status = 'DELIVERED') <> 316981
BEGIN
    ;THROW 50001, 'Check failed: DELIVERED count', 1;
END;
IF (SELECT COUNT(*) FROM CLEAN.ORDERS WHERE status = 'REFUNDED') <> 10005
BEGIN
    ;THROW 50001, 'Check failed: REFUNDED count', 1;
END;
IF (SELECT COUNT(DISTINCT city) FROM CLEAN.ORDERS) <> 4
BEGIN
    ;THROW 50001, 'Check failed: canonical city count', 1;
END;
IF EXISTS (
    SELECT 1
    FROM CLEAN.ORDERS r
    LEFT JOIN CLEAN.ORDERS d
      ON d.order_id = r.original_order_id
     AND d.status = 'DELIVERED'
    WHERE r.status = 'REFUNDED'
      AND (
          r.original_order_id IS NULL
          OR d.order_id IS NULL
          OR r.customer_id <> d.customer_id
          OR r.city <> d.city
          OR r.store_id <> d.store_id
          OR r.rider_id <> d.rider_id
          OR DATEDIFF(SECOND, TRY_CONVERT(DATETIME2(0), d.CREATED_AT_IST), TRY_CONVERT(DATETIME2(0), r.CREATED_AT_IST)) <> 21600
          OR r.is_night <> d.is_night
          OR r.is_since_launch <> d.is_since_launch
      )
)
BEGIN
    ;THROW 50001, 'Check failed: refund link or attributed flags', 1;
END;
