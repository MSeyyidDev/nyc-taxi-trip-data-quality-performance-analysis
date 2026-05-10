-- quality_checks.sql
-- Each check returns a single integer count (or a small table) that is safe to
-- aggregate into the data quality report. Section names are parsed by the
-- runner — keep the `-- name: ...` markers exactly as they are.

-- name: qc_row_count
SELECT COUNT(*) AS row_count FROM trips;

-- name: qc_null_counts_per_column
SELECT
    SUM(CASE WHEN VendorID              IS NULL THEN 1 ELSE 0 END) AS null_vendorid,
    SUM(CASE WHEN tpep_pickup_datetime  IS NULL THEN 1 ELSE 0 END) AS null_pickup,
    SUM(CASE WHEN tpep_dropoff_datetime IS NULL THEN 1 ELSE 0 END) AS null_dropoff,
    SUM(CASE WHEN passenger_count       IS NULL THEN 1 ELSE 0 END) AS null_passenger_count,
    SUM(CASE WHEN trip_distance         IS NULL THEN 1 ELSE 0 END) AS null_trip_distance,
    SUM(CASE WHEN RatecodeID            IS NULL THEN 1 ELSE 0 END) AS null_ratecode,
    SUM(CASE WHEN payment_type          IS NULL THEN 1 ELSE 0 END) AS null_payment_type,
    SUM(CASE WHEN fare_amount           IS NULL THEN 1 ELSE 0 END) AS null_fare,
    SUM(CASE WHEN tip_amount            IS NULL THEN 1 ELSE 0 END) AS null_tip,
    SUM(CASE WHEN total_amount          IS NULL THEN 1 ELSE 0 END) AS null_total,
    SUM(CASE WHEN congestion_surcharge  IS NULL THEN 1 ELSE 0 END) AS null_congestion,
    SUM(CASE WHEN Airport_fee           IS NULL THEN 1 ELSE 0 END) AS null_airport_fee
FROM trips;

-- name: qc_duplicate_trips
-- Trips that share the same vendor + pickup + dropoff + fare are very likely
-- accidental duplicates from the meter feed.
SELECT COUNT(*) AS duplicate_groups
FROM (
    SELECT VendorID, tpep_pickup_datetime, tpep_dropoff_datetime, fare_amount,
           COUNT(*) AS c
    FROM trips
    GROUP BY 1, 2, 3, 4
    HAVING COUNT(*) > 1
);

-- name: qc_negative_fare
SELECT COUNT(*) AS negative_fare
FROM trips
WHERE fare_amount < 0;

-- name: qc_negative_distance
SELECT COUNT(*) AS negative_distance
FROM trips
WHERE trip_distance < 0;

-- name: qc_negative_tip
SELECT COUNT(*) AS negative_tip
FROM trips
WHERE tip_amount < 0;

-- name: qc_zero_or_negative_passenger_count
SELECT COUNT(*) AS bad_passenger_count
FROM trips
WHERE passenger_count IS NULL OR passenger_count <= 0;

-- name: qc_dropoff_before_pickup
SELECT COUNT(*) AS dropoff_before_pickup
FROM trips
WHERE tpep_dropoff_datetime <= tpep_pickup_datetime;

-- name: qc_unrealistic_trip_duration
-- Either non-positive or longer than 24 h.
SELECT COUNT(*) AS bad_duration
FROM trips
WHERE trip_duration_minutes <= 0
   OR trip_duration_minutes > 24 * 60;

-- name: qc_unrealistic_speed
-- Implied speed > 100 mph, ignoring zero-duration trips.
SELECT COUNT(*) AS unrealistic_speed
FROM trips
WHERE trip_duration_minutes > 0
  AND trip_distance > 0
  AND (trip_distance / (trip_duration_minutes / 60.0)) > 100;

-- name: qc_invalid_payment_type
-- TLC code list: 0..6.
SELECT COUNT(*) AS invalid_payment_type
FROM trips
WHERE payment_type IS NULL
   OR payment_type NOT IN (0, 1, 2, 3, 4, 5, 6);

-- name: qc_invalid_ratecode
SELECT COUNT(*) AS invalid_ratecode
FROM trips
WHERE RatecodeID IS NULL
   OR RatecodeID NOT IN (1, 2, 3, 4, 5, 6, 99);

-- name: qc_invalid_pulocationid
SELECT COUNT(*) AS invalid_pulocationid
FROM trips
WHERE PULocationID IS NULL
   OR PULocationID < 1
   OR PULocationID > 265;

-- name: qc_invalid_dolocationid
SELECT COUNT(*) AS invalid_dolocationid
FROM trips
WHERE DOLocationID IS NULL
   OR DOLocationID < 1
   OR DOLocationID > 265;

-- name: qc_extreme_fare_outliers
-- Number of rows above the 99.9th percentile of fare_amount (positive only).
WITH p AS (
    SELECT QUANTILE_CONT(fare_amount, 0.999) AS p999
    FROM trips
    WHERE fare_amount > 0
)
SELECT COUNT(*) AS extreme_fare_outliers
FROM trips, p
WHERE trips.fare_amount > p.p999;

-- name: qc_pickup_outside_january_2024
SELECT COUNT(*) AS pickup_outside_window
FROM trips
WHERE tpep_pickup_datetime <  TIMESTAMP '2024-01-01 00:00:00'
   OR tpep_pickup_datetime >= TIMESTAMP '2024-02-01 00:00:00';
