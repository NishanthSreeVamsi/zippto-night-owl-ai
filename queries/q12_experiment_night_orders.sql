-- Q12: night orders per assigned user — free_delivery vs control, % lift
-- SQL Server / SSMS, database zippto_night_owl (CLEAN.ORDERS + dbo.experiment_assignment).
-- Base: delivered orders only since launch (as defined in questions.md);
-- per-user denominator = all assigned users (intent-to-treat).
-- Verified: free_delivery 15,754 / 21,098 = 0.7467; control 13,589 / 20,902 = 0.6501; lift +14.855%.
-- Sensitivity (if cancelled night orders are also included): lift +15.22%.

-- SINCE THERE ARE NO DUPLICATE CUSTOMERS IN EXPERIMENT ASSIGNMENT
DROP TABLE IF EXISTS #TMP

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
GROUP BY EXP.experiment_group, EXP.customer_id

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
