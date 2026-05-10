# Data Dictionary — NYC Yellow Taxi Trip Records

The dataset is published by the **New York City Taxi & Limousine Commission (TLC)**.
This project uses the **January 2024** Yellow Taxi Parquet release.

- **Landing page:** https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
- **Direct file:** https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet
- **License / attribution:** Data is published by NYC TLC for public use. Credit required: "NYC Taxi & Limousine Commission".

## Columns

| Column | Type | Description |
|---|---|---|
| `VendorID` | int | TPEP provider that supplied the record. 1 = Creative Mobile Technologies, 2 = VeriFone Inc. |
| `tpep_pickup_datetime` | timestamp | Time the meter was engaged. |
| `tpep_dropoff_datetime` | timestamp | Time the meter was disengaged. |
| `passenger_count` | int (nullable) | Number of passengers, entered by the driver. |
| `trip_distance` | double | Elapsed trip distance in miles, reported by the taximeter. |
| `RatecodeID` | int | Final rate code. 1 = Standard rate, 2 = JFK, 3 = Newark, 4 = Nassau or Westchester, 5 = Negotiated fare, 6 = Group ride, 99 = unknown / null code. |
| `store_and_fwd_flag` | char(1) | "Y" = trip held in vehicle memory before sending, "N" = sent live. |
| `PULocationID` | int | TLC Taxi Zone where the meter was engaged (1..265). |
| `DOLocationID` | int | TLC Taxi Zone where the meter was disengaged (1..265). |
| `payment_type` | int | 0 = Flex Fare trip, 1 = Credit card, 2 = Cash, 3 = No charge, 4 = Dispute, 5 = Unknown, 6 = Voided trip. |
| `fare_amount` | double | Time-and-distance fare. |
| `extra` | double | Miscellaneous extras and surcharges. |
| `mta_tax` | double | $0.50 MTA tax automatically triggered. |
| `tip_amount` | double | Tip — only populated for credit card trips (cash tips are not recorded). |
| `tolls_amount` | double | Total tolls paid. |
| `improvement_surcharge` | double | $0.30 improvement surcharge assessed on the start of the trip. |
| `total_amount` | double | Total charged to passengers (does NOT include cash tips). |
| `congestion_surcharge` | double | Congestion surcharge for trips that touch the Manhattan congestion zone. |
| `Airport_fee` | double | $1.25 airport fee (LGA / JFK pickups). |

## Project-derived fields

These exist only in the DuckDB view `trips`, computed at query time:

| Column | Definition |
|---|---|
| `trip_duration_minutes` | `EXTRACT(EPOCH FROM (tpep_dropoff_datetime - tpep_pickup_datetime)) / 60.0` |
| `pickup_hour`           | `EXTRACT(HOUR FROM tpep_pickup_datetime)` |
| `pickup_dow`            | `EXTRACT(DOW  FROM tpep_pickup_datetime)` (0 = Sunday … 6 = Saturday) |
| `pickup_day`            | `DATE_TRUNC('day', tpep_pickup_datetime)` |

## Known caveats

- TLC adds new columns occasionally (`Airport_fee` was introduced for 2024).
- `tip_amount` is unreliable for `payment_type = 2` (cash) — drivers do not log cash tips.
- A small number of rows have `tpep_dropoff_datetime <= tpep_pickup_datetime`. They must be filtered before any duration analysis.
