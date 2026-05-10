"""Apply the cleaning rules expressed in ``sql/create_tables.sql`` and write a
cleaned Parquet file.

The cleaning rules live in SQL so we do not duplicate logic between Python
and the report. This script just reads the ``trips_clean`` view and dumps it
to disk.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.db import (
    PROJECT_ROOT,
    RAW_PARQUET,
    SAMPLE_PARQUET,
    bootstrap_views,
    open_duckdb,
)


def clean(input_parquet: Path, output_parquet: Path) -> dict:
    con = open_duckdb()
    bootstrap_views(con, input_parquet)

    raw_count   = con.execute("SELECT COUNT(*) FROM trips").fetchone()[0]
    clean_count = con.execute("SELECT COUNT(*) FROM trips_clean").fetchone()[0]

    output_parquet.parent.mkdir(parents=True, exist_ok=True)
    con.execute(
        f"COPY (SELECT * FROM trips_clean) "
        f"TO '{output_parquet.as_posix()}' (FORMAT PARQUET, COMPRESSION SNAPPY)"
    )

    return {
        "raw_rows": raw_count,
        "clean_rows": clean_count,
        "removed_rows": raw_count - clean_count,
        "removed_pct": round(100.0 * (raw_count - clean_count) / raw_count, 3) if raw_count else 0.0,
        "output": str(output_parquet),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=None)
    ap.add_argument("--output", type=Path, default=None)
    args = ap.parse_args()

    inp = args.input or (RAW_PARQUET if RAW_PARQUET.exists() else SAMPLE_PARQUET)
    out = args.output or (PROJECT_ROOT / "data" / "processed" / "yellow_tripdata_2024-01_clean.parquet")

    if not inp.exists():
        print(f"[clean_data] missing input parquet: {inp}", file=sys.stderr)
        return 1

    info = clean(inp, out)
    print(f"[clean_data] {info['raw_rows']:,} -> {info['clean_rows']:,} rows "
          f"({info['removed_pct']}% removed)")
    print(f"[clean_data] wrote {info['output']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
