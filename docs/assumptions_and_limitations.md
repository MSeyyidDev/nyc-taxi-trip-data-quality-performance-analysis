# Assumptions and Limitations

## Dataset scope

- **Single month** (January 2024) of Yellow Taxi data. Findings are not seasonal.
- **No green taxis, no FHV (Uber/Lyft), no high-volume FHV.** Adding them would change every demand chart.
- **No taxi-zone shapefile** is loaded — `PULocationID` / `DOLocationID` stay numeric. A future iteration could join the official `taxi_zone_lookup.csv`.

## Quality assumptions

- Trips with `payment_type = 2` (cash) effectively have `tip_amount = 0` because cash tips are not recorded by the meter. The report mentions this; the SQL does not impute anything.
- Trips above the 99.9th percentile fare are kept in `trips_clean` but flagged. We do not auto-clip them because some legitimate JFK / Newark fixed-rate trips legitimately reach $200+.
- Implied speed > 100 mph is treated as a meter / GPS glitch. We do not attempt to repair these rows.

## Methodological limitations

- All percentages in `reports/data_quality_report.md` are computed against the **raw** row count, not the cleaned one, so "% of total" is comparable across rules.
- Day-of-week aggregations use DuckDB's `DOW` (Sunday = 0). January 2024 starts on a Monday, which means the file holds 5 Mondays but only 4 Sundays — keep that in mind when comparing daily totals.
- The committed sample (`data/sample/`) is the **first 5 000 rows** of the file. It is statistically biased toward early-January, early-morning trips. CI uses the sample only for pipeline smoke testing, not for analytical claims.

## Reproducibility

- Python 3.11 / 3.12 are tested in CI.
- `requirements.txt` pins exact versions of DuckDB, Pandas, PyArrow, and Matplotlib.
- The download script writes a SHA-256 checksum next to the Parquet file so anyone can verify they have the same bytes.
