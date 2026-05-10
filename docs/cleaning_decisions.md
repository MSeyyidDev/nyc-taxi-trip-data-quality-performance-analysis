# Cleaning Decisions

Every cleaning rule lives in **`sql/create_tables.sql`** under the
`trips_clean` view, so the documentation, the code, and the report cannot
drift apart.

## Rules applied to `trips_clean`

| Rule | SQL predicate | Why |
|---|---|---|
| Drop reversed timestamps | `tpep_dropoff_datetime > tpep_pickup_datetime` | A few thousand rows ship with dropoff <= pickup. They corrupt every duration metric. |
| Cap trip duration | `trip_duration_minutes BETWEEN 0 AND 1440` | A 24-hour ride is already an extreme upper bound for an NYC taxi. Anything longer is a meter glitch. |
| Drop negative money | `fare_amount >= 0 AND tip_amount >= 0 AND tolls_amount >= 0 AND total_amount >= 0` | Negative charges represent reversals / refunds, not real trips. |
| Drop negative distance | `trip_distance >= 0` | Same as above — physical impossibility. |
| Drop empty / oversized parties | `passenger_count BETWEEN 1 AND 9` | NULL and 0 are data-entry holes; 9+ is bigger than a NYC yellow cab can legally carry. |
| Constrain taxi-zone IDs | `PULocationID BETWEEN 1 AND 265 AND DOLocationID BETWEEN 1 AND 265` | TLC publishes 265 zones; anything else is corrupt. |
| Constrain rate codes | `RatecodeID IN (1, 2, 3, 4, 5, 6, 99)` | Only these are documented in the TLC dictionary. |
| Constrain payment types | `payment_type IN (0, 1, 2, 3, 4, 5, 6)` | Anything outside this list cannot be classified. |
| Window the file | `tpep_pickup_datetime in [2024-01-01, 2024-02-01)` | A few rows leak in from 2008 / 2009 / future dates due to meter clock errors. |

## Rules deliberately NOT applied

- We **do not drop** trips with `tip_amount = 0` for cash payments — this is the documented behaviour, not a data error.
- We **do not drop** zero-distance trips: many are legitimate cancellations or pickups within the same building.
- We **do not** clip extreme fares. Outliers are flagged in `qc_extreme_fare_outliers` for the report but kept in `trips_clean` so the analyst can decide on a per-question basis.

## Effect

On the full January 2024 file (~3 M rows) the cleaning rules typically remove
**1–2%** of records. The exact number is reported in
`reports/data_quality_report.md` after each run.
