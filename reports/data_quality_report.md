# NYC Yellow Taxi 2024-01 Data Quality Report

_Generated: 2026-05-10T18:03:46+00:00_

## Source

- **Dataset:** NYC TLC Yellow Taxi Trip Records, January 2024
- **Publisher:** NYC Taxi & Limousine Commission
- **File:** `yellow_tripdata_2024-01.parquet`
- **Size:** 47.6 MB
- **Total rows:** 2,964,624

## Cleaning summary

- Raw rows: **2,964,624**
- Clean rows: **2,756,784**
- Removed: **207,840** (7.011%)

Cleaning rules are defined in `sql/create_tables.sql` (view `trips_clean`).
They cover negative amounts, impossible passenger counts, dropoff-before-pickup,
durations outside 0..24 h, taxi-zone IDs outside 1..265, and pickups outside the
January 2024 window.

## Quality checks

| Check | Description | Count | % of total |
|---|---|---:|---:|
| `qc_row_count` | Total trip records in the file | 2,964,624 | 0.0000% |
| `qc_null_counts_per_column` | Sum of null cells across all columns | 560,648 | 18.9113% |
| `qc_duplicate_trips` | Groups of trips with identical (vendor, pickup, dropoff, fare) | 313 | 0.0106% |
| `qc_negative_fare` | Trips with negative fare_amount | 37,448 | 1.2632% |
| `qc_negative_distance` | Trips with negative trip_distance | 0 | 0.0000% |
| `qc_negative_tip` | Trips with negative tip_amount | 102 | 0.0034% |
| `qc_zero_or_negative_passenger_count` | Trips with passenger_count NULL or <= 0 | 171,627 | 5.7892% |
| `qc_dropoff_before_pickup` | Trips where dropoff_datetime <= pickup_datetime | 870 | 0.0293% |
| `qc_unrealistic_trip_duration` | Trips with duration <= 0 or > 24 hours | 886 | 0.0299% |
| `qc_unrealistic_speed` | Trips with implied speed > 100 mph | 1,024 | 0.0345% |
| `qc_invalid_payment_type` | Trips outside the TLC payment_type code list (0..6) | 0 | 0.0000% |
| `qc_invalid_ratecode` | Trips outside RatecodeID list (1..6, 99) | 140,162 | 4.7278% |
| `qc_invalid_pulocationid` | Trips with PULocationID outside taxi-zone range (1..265) | 0 | 0.0000% |
| `qc_invalid_dolocationid` | Trips with DOLocationID outside taxi-zone range (1..265) | 0 | 0.0000% |
| `qc_extreme_fare_outliers` | Trips above the 99.9th percentile fare | 2,919 | 0.0985% |
| `qc_pickup_outside_january_2024` | Pickups outside the documented file window | 18 | 0.0006% |

## Top issues

1. **`qc_zero_or_negative_passenger_count`** — 171,627 rows (5.7892%)
2. **`qc_invalid_ratecode`** — 140,162 rows (4.7278%)
3. **`qc_negative_fare`** — 37,448 rows (1.2632%)
4. **`qc_extreme_fare_outliers`** — 2,919 rows (0.0985%)
5. **`qc_unrealistic_speed`** — 1,024 rows (0.0345%)

## Concrete examples

### `qc_negative_fare`

```
(2, -13.5, -18.5)
(2, -31.5, -34.25)
(2, -5.8, -10.8)
```

### `qc_dropoff_before_pickup`

```
(datetime.datetime(2024, 1, 1, 0, 14, 29), datetime.datetime(2024, 1, 1, 0, 14, 29), 3.0)
(datetime.datetime(2024, 1, 1, 2, 47, 57), datetime.datetime(2024, 1, 1, 2, 47, 57), 52.5)
(datetime.datetime(2024, 1, 1, 3, 18, 3), datetime.datetime(2024, 1, 1, 3, 18, 3), 33.99)
```

### `qc_unrealistic_speed`

```
(2.3, 0.31666666666666665, 435.78947368421046)
(1.9, 0.1, 1139.9999999999998)
(4.0, 0.2833333333333333, 847.0588235294117)
```

## Recommendations

1. Always filter on `tpep_dropoff_datetime > tpep_pickup_datetime` before any
   duration analysis. The raw file ships with reversed timestamps.
2. Drop or flag trips with `passenger_count IS NULL OR passenger_count <= 0`
   when computing per-passenger metrics; they are ingestion artifacts, not real trips.
3. Cap `fare_amount` at the 99.9th percentile when plotting distributions —
   a handful of extreme outliers compress the rest of the histogram.
4. Treat `payment_type` 0/3/4/5/6 separately from 1 (card) and 2 (cash) when
   analysing tips: those categories almost never carry tip data.
5. Re-run this report whenever a new TLC release is published — the upstream
   schema occasionally changes (e.g. introduction of `Airport_fee` in 2024).

## Sampling note

> This report was generated from the **full January 2024 file**.
