# NYC Yellow Taxi — Data Quality & Performance Analysis

[![CI](https://github.com/MSeyyidDev/nyc-taxi-trip-data-quality-performance-analysis/actions/workflows/ci.yml/badge.svg)](https://github.com/MSeyyidDev/nyc-taxi-trip-data-quality-performance-analysis/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)](https://www.python.org/)
[![DuckDB](https://img.shields.io/badge/DuckDB-1.1.3-yellow)](https://duckdb.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

A portfolio-grade data quality and performance analysis of the **NYC Yellow Taxi
trip records** for **January 2024** (~50 MB Parquet, ~2.96 M rows). The
showcase here is **DuckDB querying Parquet directly** — no ETL, no warehouse,
no schema migrations — paired with a small set of carefully written SQL files
that the test suite parses and executes end-to-end.

> **Data source:** [NYC Taxi & Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) (public TLC trip record release).

---

## Recruiter skim

| Item | Detail |
|---|---|
| Dataset | NYC Yellow Taxi January 2024 trip records |
| Scope | 2.96M trips in the full Parquet file plus committed 5k-row CI sample |
| Tools | DuckDB, SQL, Parquet, Python, Pandas, Matplotlib, pytest |
| Main signal | Direct Parquet analytics with quality rules that remove 7.0% of rows |
| Best artifacts | [`sql/analysis_queries.sql`](sql/analysis_queries.sql), [`sql/quality_checks.sql`](sql/quality_checks.sql), [`reports/data_quality_report.md`](reports/data_quality_report.md), [`reports/figures/`](reports/figures/) |

---

## TL;DR — what this project actually shows

- **2.96 M trips** ingested directly from a 47.6 MB Parquet file.
- **16 quality checks + 13 analytical queries** in plain SQL (`sql/`), parsed and re-used by Python.
- **15 pytest tests** that run against a committed 5 000-row sample so CI never touches the network.
- **7 PNG figures** generated from real DuckDB results.
- **Real findings** (full-file numbers):
  - **7.0 %** of raw rows are removed by the quality rules.
  - **5.79 %** of rows have `passenger_count = 0` or NULL — pure ingestion artifacts.
  - **1.26 %** of rows have a negative `fare_amount` (refunds / reversals).
  - **0.029 %** of rows have a dropoff that happens *before* the pickup.
  - Cash trips (`payment_type = 2`) record an average tip of **$0.0001** because cash tips are not logged by the meter — average tip on credit-card trips is **$4.17** (28 % of fare).
  - Peak demand is **17:00–18:00**, with **197 956** trips at hour 18 alone.

---

## Stack

| Layer | Tool |
|---|---|
| Storage   | NYC TLC public Parquet |
| Engine    | **DuckDB** (`read_parquet()`, no load step) |
| Glue      | Python 3.11+, PyArrow, Pandas (only post-aggregation) |
| Charts    | Matplotlib (Agg backend) |
| Notebook  | `notebooks/01_exploratory_analysis.ipynb` |
| Tests     | pytest (15 tests, all offline against a committed sample) |
| CI        | GitHub Actions (Python 3.11 + 3.12 matrix) |

---

## Repository layout

```
.
├── data/
│   ├── raw/                  # full 47.6 MB Parquet (downloaded, gitignored)
│   ├── processed/            # cleaned Parquet output (gitignored)
│   └── sample/               # committed 5 000-row sample (~114 KB)
├── docs/
│   ├── data_dictionary.md
│   ├── cleaning_decisions.md
│   ├── assumptions_and_limitations.md
│   └── methodology.md
├── notebooks/
│   └── 01_exploratory_analysis.ipynb
├── reports/
│   ├── data_quality_report.md
│   └── figures/              # 7 PNGs
├── sql/
│   ├── create_tables.sql      # views over the Parquet
│   ├── quality_checks.sql     # 16 named blocks
│   └── analysis_queries.sql   # 13 named blocks
├── src/
│   ├── db.py
│   ├── download_data.py
│   ├── make_sample.py
│   ├── profile_data.py
│   ├── clean_data.py
│   ├── validate_data.py
│   ├── generate_figures.py
│   └── generate_report.py
├── tests/
│   └── test_validation.py
├── .github/workflows/ci.yml
├── requirements.txt
├── pyproject.toml
├── LICENSE
└── README.md
```

---

## Quickstart

```powershell
git clone https://github.com/MSeyyidDev/nyc-taxi-trip-data-quality-performance-analysis.git
cd nyc-taxi-trip-data-quality-performance-analysis

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# Pipeline
python -m src.download_data       # ~50 MB into data/raw/
python -m src.make_sample         # writes the committed 5 000-row sample
python -m src.profile_data        # column-level profile
python -m src.clean_data          # writes data/processed/*_clean.parquet
python -m src.validate_data       # rule, count, examples
python -m src.generate_figures    # writes reports/figures/*.png
python -m src.generate_report     # writes reports/data_quality_report.md

pytest -v                         # 15 tests
```

CI runs everything from `make_sample` onwards using the **committed** sample,
so the workflow never has to fetch the 50 MB file.

---

## Findings highlights

### 1. The raw file is dirtier than it looks

Even though only **0.000 %** of `fare_amount` is null, the file contains:

| Issue | Count | % of raw |
|---|---:|---:|
| `passenger_count` = 0 or NULL | 171 627 | 5.79 % |
| Negative `fare_amount` | 37 448 | 1.26 % |
| `RatecodeID` outside (1..6, 99) | 140 162 | 4.73 % |
| `dropoff <= pickup` | 870 | 0.029 % |
| Implied speed > 100 mph | 1 024 | 0.035 % |
| Pickups outside Jan 2024 | 18 | 0.0006 % |

Removing all of them strips **7.0 %** of the file. Numbers update on every
re-run; full table is in `reports/data_quality_report.md`.

### 2. Tips are a payment-channel artifact, not behaviour

Average tip per trip:

| `payment_type` | Average tip (USD) | Average tip / fare |
|---|---:|---:|
| 1 — Credit card | **$4.17** | **28.1 %** |
| 2 — Cash | $0.0001 | 0.001 % |
| 3 — No charge | $0.006 | 0.05 % |
| 4 — Dispute | $0.005 | 0.05 % |

Cash trips effectively report zero tip because the meter does not log them.
Any "average tip" reported without splitting on `payment_type` is misleading.

### 3. Demand is bimodal, fare-per-trip is not

Peak demand: **17:00 (193 368 trips)** and **18:00 (197 956 trips)**.
Highest **average fare** instead falls at **05:00 ($27.90)** and **04:00 ($23.43)** —
those are mostly long airport runs at low volume, not commuter traffic.

![Average fare by hour of day](reports/figures/avg_fare_by_hour_of_day.png)

---

## Charts

![Fare distribution](reports/figures/fare_distribution.png)

![Trip distance distribution](reports/figures/trip_distance_distribution.png)

![Tip by payment type](reports/figures/tip_by_payment_type.png)

![Total revenue per day](reports/figures/revenue_per_day.png)

Additional figures live under `reports/figures/`:

- `trip_duration_outliers.png` — boxplot of cleaned durations.
- `top_pickup_zones.png` — top 20 `PULocationID`s.

---

## SQL surface

Every chart and every report number is produced by SQL that you can grep for:

- **`sql/create_tables.sql`** — declares `trips` and `trips_clean` views over the Parquet.
- **`sql/quality_checks.sql`** — 16 named blocks (`-- name: qc_*`).
- **`sql/analysis_queries.sql`** — 13 named blocks (`-- name: ...`).

The blocks are extracted by `src/db.py::parse_named_sql` so any name is
runnable from Python:

```python
from src.db import RAW_PARQUET, bootstrap_views, open_duckdb, read_named_sql

con = open_duckdb()
bootstrap_views(con, RAW_PARQUET)
queries = read_named_sql("analysis_queries.sql")
df = con.execute(queries["avg_fare_by_hour_of_day"]).fetchdf()
```

---

## Documentation

- [`docs/data_dictionary.md`](docs/data_dictionary.md) — every column, every TLC code.
- [`docs/cleaning_decisions.md`](docs/cleaning_decisions.md) — the rules behind `trips_clean` and why.
- [`docs/assumptions_and_limitations.md`](docs/assumptions_and_limitations.md) — what this project is **not**.
- [`docs/methodology.md`](docs/methodology.md) — stack choice, pipeline shape, reproducibility recipe.
- [`reports/data_quality_report.md`](reports/data_quality_report.md) — auto-generated, with real numbers.

---

## License

MIT — see [`LICENSE`](LICENSE).

Trip data © **NYC Taxi & Limousine Commission**, used under the public TLC release.
