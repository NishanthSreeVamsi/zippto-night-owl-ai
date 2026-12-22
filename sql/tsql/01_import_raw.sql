-- Loads the raw CSVs into dbo tables (original SSMS import).
-- Update the path below if this copy of the repo lives somewhere else.
SET NOCOUNT ON;
USE zippto_night_owl;
GO

TRUNCATE TABLE dbo.orders;
BULK INSERT dbo.orders
FROM 'C:\path\to\zippto-night-owl\data\raw\orders.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = ',', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK, MAXERRORS = 0);

TRUNCATE TABLE dbo.customers;
BULK INSERT dbo.customers
FROM 'C:\path\to\zippto-night-owl\data\raw\customers.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = ',', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK, MAXERRORS = 0);

TRUNCATE TABLE dbo.experiment_assignment;
BULK INSERT dbo.experiment_assignment
FROM 'C:\path\to\zippto-night-owl\data\raw\experiment_assignment.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = ',', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK, MAXERRORS = 0);

TRUNCATE TABLE dbo.stores;
BULK INSERT dbo.stores
FROM 'C:\path\to\zippto-night-owl\data\raw\stores.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = ',', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK, MAXERRORS = 0);

TRUNCATE TABLE dbo.riders;
BULK INSERT dbo.riders
FROM 'C:\path\to\zippto-night-owl\data\raw\riders.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = ',', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK, MAXERRORS = 0);

TRUNCATE TABLE dbo.cost_rider_by_hour;
BULK INSERT dbo.cost_rider_by_hour
FROM 'C:\path\to\zippto-night-owl\data\raw\cost_rider_by_hour.csv'
WITH (FIRSTROW = 2, FIELDTERMINATOR = ',', ROWTERMINATOR = '0x0a', CODEPAGE = '65001', TABLOCK, MAXERRORS = 0);
