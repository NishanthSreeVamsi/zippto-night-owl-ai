-- SQL Server setup for the original SSMS work (database zippto_night_owl).
-- Run once before 01_import_raw.sql and clean_orders.sql.
SET NOCOUNT ON;

IF DB_ID(N'zippto_night_owl') IS NULL
BEGIN
    CREATE DATABASE zippto_night_owl;
END;
GO

USE zippto_night_owl;
GO

IF SCHEMA_ID(N'clean') IS NULL
    EXEC(N'CREATE SCHEMA clean;');
GO

-- Raw imports: every column is VARCHAR so the CSV text is loaded exactly as-is.
-- No primary keys or constraints: the raw files contain duplicate order_ids and
-- mixed formats on purpose; cleaning happens in a later layer/view.

IF OBJECT_ID(N'dbo.orders', N'U') IS NOT NULL DROP TABLE dbo.orders;
CREATE TABLE dbo.orders (
    order_id          VARCHAR(100) NULL,
    customer_id       VARCHAR(100) NULL,
    store_id          VARCHAR(100) NULL,
    rider_id          VARCHAR(100) NULL,
    city              VARCHAR(100) NULL,
    created_at        VARCHAR(100) NULL,
    source_system     VARCHAR(100) NULL,
    status            VARCHAR(100) NULL,
    gmv               VARCHAR(100) NULL,
    discount          VARCHAR(100) NULL,
    delivery_fee      VARCHAR(100) NULL,
    promo_code        VARCHAR(100) NULL,
    promised_minutes  VARCHAR(100) NULL,
    delivered_minutes VARCHAR(100) NULL,
    is_test           VARCHAR(100) NULL
);

IF OBJECT_ID(N'dbo.customers', N'U') IS NOT NULL DROP TABLE dbo.customers;
CREATE TABLE dbo.customers (
    customer_id VARCHAR(50) NULL,
    city        VARCHAR(50) NULL,
    signup_date VARCHAR(50) NULL
);

IF OBJECT_ID(N'dbo.experiment_assignment', N'U') IS NOT NULL DROP TABLE dbo.experiment_assignment;
CREATE TABLE dbo.experiment_assignment (
    customer_id      VARCHAR(50) NULL,
    experiment_group VARCHAR(50) NULL,
    assigned_at      VARCHAR(50) NULL
);

IF OBJECT_ID(N'dbo.stores', N'U') IS NOT NULL DROP TABLE dbo.stores;
CREATE TABLE dbo.stores (
    store_id      VARCHAR(50) NULL,
    city          VARCHAR(50) NULL,
    night_enabled VARCHAR(50) NULL
);

IF OBJECT_ID(N'dbo.riders', N'U') IS NOT NULL DROP TABLE dbo.riders;
CREATE TABLE dbo.riders (
    rider_id VARCHAR(50) NULL,
    city     VARCHAR(50) NULL
);

IF OBJECT_ID(N'dbo.cost_rider_by_hour', N'U') IS NOT NULL DROP TABLE dbo.cost_rider_by_hour;
CREATE TABLE dbo.cost_rider_by_hour (
    hour                 VARCHAR(50) NULL,
    rider_cost_per_order VARCHAR(50) NULL
);

IF OBJECT_ID(N'dbo.cost_sheet', N'U') IS NOT NULL DROP TABLE dbo.cost_sheet;
CREATE TABLE dbo.cost_sheet (
    gross_margin_on_goods                      VARCHAR(50)  NULL,
    packaging_cost_per_order                   VARCHAR(50)  NULL,
    night_store_cost_per_store_per_night_inr   VARCHAR(50)  NULL,
    notes                                      VARCHAR(500) NULL
);

INSERT INTO dbo.cost_sheet (
    gross_margin_on_goods,
    packaging_cost_per_order,
    night_store_cost_per_store_per_night_inr,
    notes
)
VALUES (
    '0.22',
    '7.0',
    '2300.0',
    'Net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00-04:00 IST) since launch, spread over that store-night''s orders.'
);
