-- analysis_queries.sql
-- All analysis runs on `trips_clean` so figures and report numbers are not
-- distorted by garbage rows. Each block has a `-- name:` marker.

-- name: fare_distribution_buckets
SELECT bucket, COUNT(*) AS trips
FROM (
    SELECT CASE
        WHEN fare_amount <  0   THEN '-'
        WHEN fare_amount <  5   THEN '0-5'
        WHEN fare_amount < 10   THEN '5-10'
        WHEN fare_amount < 20   THEN '10-20'
        WHEN fare_amount < 30   THEN '20-30'
        WHEN fare_amount < 50   THEN '30-50'
        WHEN fare_amount < 100  THEN '50-100'
        ELSE '100+'
    END AS bucket
    FROM trips_clean
)
GROUP BY bucket
ORDER BY MIN(CASE bucket
    WHEN '-'      THEN -1
    WHEN '0-5'    THEN 0
    WHEN '5-10'   THEN 1
    WHEN '10-20'  THEN 2
    WHEN '20-30'  THEN 3
    WHEN '30-50'  THEN 4
    WHEN '50-100' THEN 5
    ELSE 6 END);

-- name: trip_distance_distribution_buckets
SELECT bucket, COUNT(*) AS trips
FROM (
    SELECT CASE
        WHEN trip_distance <  1   THEN '0-1'
        WHEN trip_distance <  3   THEN '1-3'
        WHEN trip_distance <  5   THEN '3-5'
        WHEN trip_distance < 10   THEN '5-10'
        WHEN trip_distance < 20   THEN '10-20'
        ELSE '20+'
    END AS bucket
    FROM trips_clean
)
GROUP BY bucket
ORDER BY MIN(CASE bucket
    WHEN '0-1'   THEN 0
    WHEN '1-3'   THEN 1
    WHEN '3-5'   THEN 2
    WHEN '5-10'  THEN 3
    WHEN '10-20' THEN 4
    ELSE 5 END);

-- name: tip_amount_by_payment_type
SELECT
    payment_type,
    COUNT(*)            AS trips,
    AVG(tip_amount)     AS avg_tip,
    MEDIAN(tip_amount)  AS median_tip
FROM trips_clean
GROUP BY payment_type
ORDER BY payment_type;

-- name: avg_fare_by_hour_of_day
SELECT pickup_hour,
       COUNT(*)        AS trips,
       AVG(fare_amount) AS avg_fare
FROM trips_clean
GROUP BY pickup_hour
ORDER BY pickup_hour;

-- name: avg_fare_by_day_of_week
-- DuckDB DOW: 0 = Sunday ... 6 = Saturday.
SELECT pickup_dow,
       COUNT(*)        AS trips,
       AVG(fare_amount) AS avg_fare
FROM trips_clean
GROUP BY pickup_dow
ORDER BY pickup_dow;

-- name: avg_trip_duration_by_hour
SELECT pickup_hour,
       AVG(trip_duration_minutes) AS avg_duration_minutes
FROM trips_clean
GROUP BY pickup_hour
ORDER BY pickup_hour;

-- name: top_pickup_zones
SELECT PULocationID, COUNT(*) AS trips
FROM trips_clean
GROUP BY PULocationID
ORDER BY trips DESC
LIMIT 20;

-- name: top_dropoff_zones
SELECT DOLocationID, COUNT(*) AS trips
FROM trips_clean
GROUP BY DOLocationID
ORDER BY trips DESC
LIMIT 20;

-- name: payment_type_share
SELECT
    payment_type,
    COUNT(*) AS trips,
    100.0 * COUNT(*) / SUM(COUNT(*)) OVER () AS share_pct
FROM trips_clean
GROUP BY payment_type
ORDER BY trips DESC;

-- name: tip_pct_by_passenger_count
SELECT
    passenger_count,
    COUNT(*) AS trips,
    AVG(CASE WHEN fare_amount > 0
             THEN 100.0 * tip_amount / fare_amount
             ELSE NULL END) AS avg_tip_pct
FROM trips_clean
GROUP BY passenger_count
ORDER BY passenger_count;

-- name: revenue_per_day
SELECT pickup_day, SUM(total_amount) AS revenue
FROM trips_clean
GROUP BY pickup_day
ORDER BY pickup_day;

-- name: peak_demand_hours
-- Top hours by raw trip count.
SELECT pickup_hour, COUNT(*) AS trips
FROM trips_clean
GROUP BY pickup_hour
ORDER BY trips DESC
LIMIT 5;

-- name: trip_duration_outliers
-- 20 longest sane trips (durations are already capped at 24 h by trips_clean).
SELECT
    tpep_pickup_datetime,
    tpep_dropoff_datetime,
    trip_duration_minutes,
    trip_distance,
    fare_amount
FROM trips_clean
ORDER BY trip_duration_minutes DESC
LIMIT 20;
