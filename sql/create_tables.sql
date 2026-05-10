-- create_tables.sql
-- DuckDB views and macros that wrap the Parquet file as a logical "table".
-- DuckDB reads Parquet directly, so we never need a real ETL load step.

-- name: drop_views
DROP VIEW IF EXISTS trips;
DROP VIEW IF EXISTS trips_clean;

-- name: trips_view
-- Raw view: every row, exactly as published by NYC TLC.
CREATE OR REPLACE VIEW trips AS
SELECT
    VendorID,
    tpep_pickup_datetime,
    tpep_dropoff_datetime,
    passenger_count,
    trip_distance,
    RatecodeID,
    store_and_fwd_flag,
    PULocationID,
    DOLocationID,
    payment_type,
    fare_amount,
    extra,
    mta_tax,
    tip_amount,
    tolls_amount,
    improvement_surcharge,
    total_amount,
    congestion_surcharge,
    Airport_fee,
    -- Derived helpers used by analysis_queries.sql
    EXTRACT(EPOCH FROM (tpep_dropoff_datetime - tpep_pickup_datetime)) / 60.0
        AS trip_duration_minutes,
    EXTRACT(HOUR FROM tpep_pickup_datetime) AS pickup_hour,
    EXTRACT(DOW  FROM tpep_pickup_datetime) AS pickup_dow,
    DATE_TRUNC('day', tpep_pickup_datetime)  AS pickup_day
FROM read_parquet(?);

-- name: trips_clean_view
-- Cleaned view: applies the same rules as src/clean_data.py.
CREATE OR REPLACE VIEW trips_clean AS
SELECT *
FROM trips
WHERE tpep_dropoff_datetime > tpep_pickup_datetime
  AND trip_duration_minutes BETWEEN 0 AND 24 * 60
  AND fare_amount     >= 0
  AND tip_amount      >= 0
  AND tolls_amount    >= 0
  AND total_amount    >= 0
  AND trip_distance   >= 0
  AND passenger_count >= 1
  AND passenger_count <= 9
  AND PULocationID BETWEEN 1 AND 265
  AND DOLocationID BETWEEN 1 AND 265
  AND RatecodeID IN (1, 2, 3, 4, 5, 6, 99)
  AND payment_type IN (0, 1, 2, 3, 4, 5, 6)
  AND tpep_pickup_datetime >= TIMESTAMP '2024-01-01 00:00:00'
  AND tpep_pickup_datetime <  TIMESTAMP '2024-02-01 00:00:00';
