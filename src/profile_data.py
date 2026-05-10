"""Produce a column-level profile of a Parquet file using DuckDB.

Prints null %, dtype, distinct count, min/max/mean for every column. The
output is also returned as a list of dicts so the report generator can pick
it up without re-running the queries.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List

import duckdb

from src.db import RAW_PARQUET, SAMPLE_PARQUET, open_duckdb


def profile(parquet_path: Path) -> List[Dict[str, Any]]:
    con = open_duckdb()
    safe = str(parquet_path).replace("'", "''")
    con.execute(f"CREATE OR REPLACE VIEW t AS SELECT * FROM read_parquet('{safe}')")

    n_rows = con.execute("SELECT COUNT(*) FROM t").fetchone()[0]
    cols = con.execute("PRAGMA table_info('t')").fetchall()

    rows: List[Dict[str, Any]] = []
    for col in cols:
        name, dtype = col[1], col[2]
        sql = f"""
            SELECT
                COUNT(*) - COUNT("{name}")     AS nulls,
                COUNT(DISTINCT "{name}")        AS distinct_count
            FROM t
        """
        nulls, distinct_count = con.execute(sql).fetchone()
        null_pct = (100.0 * nulls / n_rows) if n_rows else 0.0

        stats: Dict[str, Any] = {
            "column": name,
            "dtype": dtype,
            "nulls": nulls,
            "null_pct": round(null_pct, 4),
            "distinct": distinct_count,
        }

        if any(t in dtype.upper() for t in ("INT", "DECIMAL", "DOUBLE", "FLOAT", "BIGINT", "REAL")):
            mn, mx, mean = con.execute(
                f'SELECT MIN("{name}"), MAX("{name}"), AVG("{name}") FROM t'
            ).fetchone()
            stats.update({"min": mn, "max": mx, "mean": mean})
        elif "TIMESTAMP" in dtype.upper() or "DATE" in dtype.upper():
            mn, mx = con.execute(
                f'SELECT MIN("{name}"), MAX("{name}") FROM t'
            ).fetchone()
            stats.update({"min": mn, "max": mx})

        rows.append(stats)

    return rows


def print_profile(rows: List[Dict[str, Any]]) -> None:
    header = f"{'column':<28} {'dtype':<14} {'nulls':>10} {'null_%':>7} {'distinct':>10}"
    print(header)
    print("-" * len(header))
    for r in rows:
        print(f"{r['column']:<28} {r['dtype']:<14} {r['nulls']:>10} "
              f"{r['null_pct']:>7.3f} {r['distinct']:>10}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet", type=Path, default=None,
                    help="Path to the Parquet file (defaults to data/raw, falls back to data/sample)")
    args = ap.parse_args()

    parquet = args.parquet
    if parquet is None:
        parquet = RAW_PARQUET if RAW_PARQUET.exists() else SAMPLE_PARQUET
    if not parquet.exists():
        print(f"[profile_data] missing Parquet: {parquet}", file=sys.stderr)
        return 1

    rows = profile(parquet)
    print(f"[profile_data] file: {parquet}")
    print(f"[profile_data] columns: {len(rows)}")
    print_profile(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
