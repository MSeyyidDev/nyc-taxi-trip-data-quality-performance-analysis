# Methodology

## Stack choice

| Tool | Why it is here |
|---|---|
| **DuckDB** | Reads Parquet directly with predicate pushdown. No load step, no database server, no schema migrations. The whole 50 MB file is queryable on a laptop in seconds. |
| **PyArrow** | Used only to slice the first 5 000 rows for the committed sample and to write Snappy-compressed Parquet. |
| **Pandas** | Reserved for tiny post-aggregation results that need to flow into Matplotlib. We deliberately do not load the full file into a DataFrame. |
| **Matplotlib** | Static PNG output, easy to embed in GitHub Markdown. |
| **pytest** | Validates SQL parsing, cleaning rules, and the pipeline against a committed 5 000-row sample so CI is fully offline. |

## Why "DuckDB over Parquet" instead of CSV / SQLite

- CSV would force a row-oriented scan; the file is column-oriented and 7x smaller as Parquet.
- SQLite would require an explicit `CREATE TABLE` + `INSERT` step. We do not want that ETL bottleneck for an exploratory project.
- DuckDB's `read_parquet()` exploits column statistics (min/max/null) so most quality checks finish in well under a second.

## Pipeline shape

```
download_data.py  -> data/raw/yellow_tripdata_2024-01.parquet
make_sample.py    -> data/sample/yellow_tripdata_2024-01_sample.parquet
profile_data.py   -> stdout column profile
clean_data.py     -> data/processed/*_clean.parquet
validate_data.py  -> rule, count, examples
generate_figures.py -> reports/figures/*.png
generate_report.py  -> reports/data_quality_report.md
```

Every script except `download_data.py` and `make_sample.py` works on either
the raw file or the committed sample, so the same code path runs locally and
in CI.

## SQL organisation

- **`sql/create_tables.sql`** declares the `trips` and `trips_clean` views. The Parquet path is bound as a parameter so the same SQL can target raw or sample.
- **`sql/quality_checks.sql`** contains 16 named blocks; each returns a single integer count.
- **`sql/analysis_queries.sql`** contains 13 named blocks; each returns a small aggregate that fits comfortably in memory.

Each block is preceded by a `-- name: <id>` marker. `src/db.py::parse_named_sql`
splits the file on those markers so any block can be executed by name.

## Reproducibility

1. `python -m venv .venv && .venv\Scripts\activate`
2. `pip install -r requirements.txt`
3. `python src/download_data.py`
4. `python src/make_sample.py`
5. `python src/profile_data.py`
6. `python src/clean_data.py`
7. `python src/generate_figures.py`
8. `python src/generate_report.py`
9. `pytest -v`

CI runs steps 5–9 against the committed sample only.
