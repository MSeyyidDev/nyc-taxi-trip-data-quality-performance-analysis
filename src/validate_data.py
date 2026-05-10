"""Run rule-based validations and return ``(rule, count, examples)`` tuples.

Each rule comes from ``sql/quality_checks.sql``. For rules that return a single
count we attach up to 3 example rows so the report can show concrete evidence.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional

from src.db import (
    RAW_PARQUET,
    SAMPLE_PARQUET,
    bootstrap_views,
    open_duckdb,
    read_named_sql,
)

# Optional, hand-written example queries for the most interesting rules.
EXAMPLE_SQL = {
    "qc_dropoff_before_pickup": """
        SELECT tpep_pickup_datetime, tpep_dropoff_datetime, fare_amount
        FROM trips
        WHERE tpep_dropoff_datetime <= tpep_pickup_datetime
        LIMIT 3
    """,
    "qc_negative_fare": """
        SELECT VendorID, fare_amount, total_amount
        FROM trips
        WHERE fare_amount < 0
        LIMIT 3
    """,
    "qc_unrealistic_speed": """
        SELECT trip_distance, trip_duration_minutes,
               trip_distance / (trip_duration_minutes / 60.0) AS mph
        FROM trips
        WHERE trip_duration_minutes > 0
          AND trip_distance > 0
          AND (trip_distance / (trip_duration_minutes / 60.0)) > 100
        LIMIT 3
    """,
}


@dataclass
class RuleResult:
    rule: str
    count: int
    examples: List[tuple]

    def to_dict(self) -> dict:
        return {"rule": self.rule, "count": self.count, "examples": self.examples}


def _scalar_count(row) -> Optional[int]:
    """Return the first integer-like value in a row, or None if there is none."""
    if row is None:
        return None
    for value in row:
        if isinstance(value, (int, float)):
            return int(value)
    return None


def validate(parquet_path: Path) -> List[RuleResult]:
    con = open_duckdb()
    bootstrap_views(con, parquet_path)
    checks = read_named_sql("quality_checks.sql")

    results: List[RuleResult] = []
    for name, sql in checks.items():
        try:
            rows = con.execute(sql).fetchall()
        except Exception as exc:
            results.append(RuleResult(name, -1, [(f"ERROR: {exc}",)]))
            continue

        # Most QC queries return a single row of counts; sum those numbers.
        count: int = 0
        if rows and len(rows) == 1:
            scalar = _scalar_count(rows[0])
            if scalar is not None:
                count = sum(int(v) for v in rows[0] if isinstance(v, (int, float)))
            else:
                count = len(rows)
        else:
            count = len(rows)

        examples: List[tuple] = []
        if name in EXAMPLE_SQL:
            try:
                examples = con.execute(EXAMPLE_SQL[name]).fetchall()
            except Exception:
                examples = []

        results.append(RuleResult(name, count, examples))

    return results


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet", type=Path, default=None)
    args = ap.parse_args()

    parquet = args.parquet or (RAW_PARQUET if RAW_PARQUET.exists() else SAMPLE_PARQUET)
    if not parquet.exists():
        print(f"[validate_data] missing parquet: {parquet}", file=sys.stderr)
        return 1

    results = validate(parquet)
    width = max(len(r.rule) for r in results)
    for r in results:
        print(f"{r.rule:<{width}}  {r.count:>12,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
