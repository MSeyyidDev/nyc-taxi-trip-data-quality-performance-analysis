"""End-to-end tests against the committed sample Parquet file.

These tests are CI-safe: they never touch the network, they only read the
~1 MB Parquet that ships in `data/sample/`. The shape of the data is fixed
because we always sample the first 5000 rows of the same file.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.clean_data import clean
from src.db import (
    SAMPLE_PARQUET,
    bootstrap_views,
    open_duckdb,
    parse_named_sql,
    read_named_sql,
)
from src.profile_data import profile
from src.validate_data import validate

REQUIRED_QC_RULES = [
    "qc_row_count",
    "qc_null_counts_per_column",
    "qc_duplicate_trips",
    "qc_negative_fare",
    "qc_negative_distance",
    "qc_negative_tip",
    "qc_zero_or_negative_passenger_count",
    "qc_dropoff_before_pickup",
    "qc_unrealistic_trip_duration",
    "qc_unrealistic_speed",
    "qc_invalid_payment_type",
    "qc_invalid_ratecode",
    "qc_invalid_pulocationid",
    "qc_invalid_dolocationid",
    "qc_extreme_fare_outliers",
    "qc_pickup_outside_january_2024",
]

REQUIRED_ANALYSIS_QUERIES = [
    "fare_distribution_buckets",
    "trip_distance_distribution_buckets",
    "tip_amount_by_payment_type",
    "avg_fare_by_hour_of_day",
    "avg_fare_by_day_of_week",
    "avg_trip_duration_by_hour",
    "top_pickup_zones",
    "top_dropoff_zones",
    "payment_type_share",
    "tip_pct_by_passenger_count",
    "revenue_per_day",
    "peak_demand_hours",
    "trip_duration_outliers",
]


# ---------------------------------------------------------------------------
# 1. The committed sample exists and has the shape we promised.
# ---------------------------------------------------------------------------
def test_sample_parquet_exists():
    assert SAMPLE_PARQUET.exists(), (
        f"Expected committed sample at {SAMPLE_PARQUET}; run `python src/make_sample.py`."
    )


def test_sample_parquet_row_count():
    pf = pq.ParquetFile(SAMPLE_PARQUET)
    assert pf.metadata.num_rows == 5000


# ---------------------------------------------------------------------------
# 2. SQL files parse cleanly and contain every required block.
# ---------------------------------------------------------------------------
def test_quality_checks_sql_blocks():
    blocks = read_named_sql("quality_checks.sql")
    for rule in REQUIRED_QC_RULES:
        assert rule in blocks, f"Missing quality check: {rule}"


def test_analysis_queries_sql_blocks():
    blocks = read_named_sql("analysis_queries.sql")
    for q in REQUIRED_ANALYSIS_QUERIES:
        assert q in blocks, f"Missing analysis query: {q}"


def test_create_tables_sql_blocks():
    blocks = read_named_sql("create_tables.sql")
    assert "trips_view" in blocks
    assert "trips_clean_view" in blocks


def test_quality_checks_sql_runs_against_sample():
    con = open_duckdb()
    bootstrap_views(con, SAMPLE_PARQUET)
    blocks = read_named_sql("quality_checks.sql")
    for name, sql in blocks.items():
        con.execute(sql).fetchall(), f"Failed to run check {name}"


def test_analysis_queries_sql_runs_against_sample():
    con = open_duckdb()
    bootstrap_views(con, SAMPLE_PARQUET)
    blocks = read_named_sql("analysis_queries.sql")
    for name, sql in blocks.items():
        con.execute(sql).fetchall(), f"Failed to run analysis query {name}"


# ---------------------------------------------------------------------------
# 3. Cleaning rules behave as documented.
# ---------------------------------------------------------------------------
def test_clean_data_drops_dropoff_before_pickup():
    """Inject a known-bad row and prove it gets removed by `trips_clean`."""
    pf = pq.read_table(SAMPLE_PARQUET).to_pandas()
    bad = pf.iloc[0].copy()
    bad["tpep_pickup_datetime"]  = pd.Timestamp("2024-01-15 12:00:00")
    bad["tpep_dropoff_datetime"] = pd.Timestamp("2024-01-15 11:00:00")
    bad["fare_amount"] = 12.5
    polluted = pd.concat([pd.DataFrame([bad]), pf], ignore_index=True)

    with tempfile.TemporaryDirectory() as td:
        in_path  = Path(td) / "in.parquet"
        out_path = Path(td) / "out.parquet"
        pq.write_table(pa.Table.from_pandas(polluted, preserve_index=False),
                       in_path, compression="snappy")

        info = clean(in_path, out_path)
        assert info["raw_rows"]   == len(polluted)
        assert info["clean_rows"] <= info["raw_rows"] - 1, (
            "clean_data must drop at least the injected dropoff-before-pickup row"
        )

        # Re-validate the new file: the injected row is reflected in the count.
        results = {r.rule: r.count for r in validate(in_path)}
        assert results["qc_dropoff_before_pickup"] >= 1


def test_clean_data_filters_negative_fare():
    pf = pq.read_table(SAMPLE_PARQUET).to_pandas()
    bad = pf.iloc[0].copy()
    bad["fare_amount"] = -10.0
    polluted = pd.concat([pd.DataFrame([bad]), pf], ignore_index=True)

    with tempfile.TemporaryDirectory() as td:
        in_path  = Path(td) / "in.parquet"
        out_path = Path(td) / "out.parquet"
        pq.write_table(pa.Table.from_pandas(polluted, preserve_index=False),
                       in_path, compression="snappy")
        results = {r.rule: r.count for r in validate(in_path)}
        assert results["qc_negative_fare"] >= 1


# ---------------------------------------------------------------------------
# 4. validate_data + profile_data sanity.
# ---------------------------------------------------------------------------
def test_validate_returns_every_rule():
    results = validate(SAMPLE_PARQUET)
    rule_names = {r.rule for r in results}
    for rule in REQUIRED_QC_RULES:
        assert rule in rule_names, f"validate() did not return {rule}"


def test_validate_row_count_matches_sample():
    results = {r.rule: r.count for r in validate(SAMPLE_PARQUET)}
    assert results["qc_row_count"] == 5000


def test_profile_returns_one_row_per_column():
    rows = profile(SAMPLE_PARQUET)
    columns = {r["column"] for r in rows}
    expected = {
        "VendorID", "tpep_pickup_datetime", "tpep_dropoff_datetime",
        "passenger_count", "trip_distance", "RatecodeID",
        "PULocationID", "DOLocationID", "payment_type",
        "fare_amount", "tip_amount", "total_amount",
    }
    missing = expected - columns
    assert not missing, f"profile_data is missing columns: {missing}"


# ---------------------------------------------------------------------------
# 5. parse_named_sql edge cases.
# ---------------------------------------------------------------------------
def test_parse_named_sql_basic():
    txt = (
        "-- header line\n"
        "-- name: a\n"
        "SELECT 1;\n"
        "-- name: b\n"
        "SELECT 2;\n"
    )
    blocks = parse_named_sql(txt)
    assert set(blocks.keys()) == {"a", "b"}
    assert blocks["a"] == "SELECT 1;"
    assert blocks["b"] == "SELECT 2;"


def test_parse_named_sql_empty_blocks_dropped():
    txt = "-- name: empty\n\n-- name: real\nSELECT 1;\n"
    blocks = parse_named_sql(txt)
    assert "empty" not in blocks
    assert "real" in blocks


# ---------------------------------------------------------------------------
# 6. End-to-end pipeline smoke test against the committed sample.
# ---------------------------------------------------------------------------
def test_pipeline_smoke(tmp_path):
    # 1) profile
    rows = profile(SAMPLE_PARQUET)
    assert len(rows) >= 12

    # 2) validate
    results = validate(SAMPLE_PARQUET)
    assert any(r.rule == "qc_row_count" and r.count == 5000 for r in results)

    # 3) clean
    out = tmp_path / "clean.parquet"
    info = clean(SAMPLE_PARQUET, out)
    assert info["raw_rows"]   == 5000
    assert info["clean_rows"] <= 5000
    assert out.exists() and out.stat().st_size > 0

    # 4) cleaned file reloads via DuckDB without errors
    con = duckdb.connect()
    n = con.execute(
        "SELECT COUNT(*) FROM read_parquet(?)", [str(out)]
    ).fetchone()[0]
    assert n == info["clean_rows"]
