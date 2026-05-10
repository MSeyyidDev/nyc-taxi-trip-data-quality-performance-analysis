"""Build ``reports/data_quality_report.md`` from real DuckDB results.

The report is meant to be re-rendered in CI or locally so the numbers always
match the parquet that was used.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.db import (
    PROJECT_ROOT,
    RAW_PARQUET,
    SAMPLE_PARQUET,
    bootstrap_views,
    open_duckdb,
    read_named_sql,
)
from src.validate_data import validate

REPORT_PATH = PROJECT_ROOT / "reports" / "data_quality_report.md"


RULE_DESCRIPTIONS = {
    "qc_row_count":                       "Total trip records in the file",
    "qc_null_counts_per_column":          "Sum of null cells across all columns",
    "qc_duplicate_trips":                 "Groups of trips with identical (vendor, pickup, dropoff, fare)",
    "qc_negative_fare":                   "Trips with negative fare_amount",
    "qc_negative_distance":               "Trips with negative trip_distance",
    "qc_negative_tip":                    "Trips with negative tip_amount",
    "qc_zero_or_negative_passenger_count":"Trips with passenger_count NULL or <= 0",
    "qc_dropoff_before_pickup":           "Trips where dropoff_datetime <= pickup_datetime",
    "qc_unrealistic_trip_duration":       "Trips with duration <= 0 or > 24 hours",
    "qc_unrealistic_speed":               "Trips with implied speed > 100 mph",
    "qc_invalid_payment_type":            "Trips outside the TLC payment_type code list (0..6)",
    "qc_invalid_ratecode":                "Trips outside RatecodeID list (1..6, 99)",
    "qc_invalid_pulocationid":            "Trips with PULocationID outside taxi-zone range (1..265)",
    "qc_invalid_dolocationid":            "Trips with DOLocationID outside taxi-zone range (1..265)",
    "qc_extreme_fare_outliers":           "Trips above the 99.9th percentile fare",
    "qc_pickup_outside_january_2024":     "Pickups outside the documented file window",
}


def render(parquet_path: Path) -> str:
    con = open_duckdb()
    bootstrap_views(con, parquet_path)

    raw_rows   = con.execute("SELECT COUNT(*) FROM trips").fetchone()[0]
    clean_rows = con.execute("SELECT COUNT(*) FROM trips_clean").fetchone()[0]
    removed    = raw_rows - clean_rows
    removed_pct = (100.0 * removed / raw_rows) if raw_rows else 0.0

    file_size_mb = parquet_path.stat().st_size / (1024 * 1024)

    rule_results = validate(parquet_path)

    lines: list[str] = []
    lines.append("# NYC Yellow Taxi 2024-01 Data Quality Report")
    lines.append("")
    lines.append(f"_Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}_")
    lines.append("")
    lines.append("## Source")
    lines.append("")
    lines.append("- **Dataset:** NYC TLC Yellow Taxi Trip Records, January 2024")
    lines.append("- **Publisher:** NYC Taxi & Limousine Commission")
    lines.append(f"- **File:** `{parquet_path.name}`")
    lines.append(f"- **Size:** {file_size_mb:.1f} MB")
    lines.append(f"- **Total rows:** {raw_rows:,}")
    lines.append("")
    lines.append("## Cleaning summary")
    lines.append("")
    lines.append(f"- Raw rows: **{raw_rows:,}**")
    lines.append(f"- Clean rows: **{clean_rows:,}**")
    lines.append(f"- Removed: **{removed:,}** ({removed_pct:.3f}%)")
    lines.append("")
    lines.append("Cleaning rules are defined in `sql/create_tables.sql` (view `trips_clean`).")
    lines.append("They cover negative amounts, impossible passenger counts, dropoff-before-pickup,")
    lines.append("durations outside 0..24 h, taxi-zone IDs outside 1..265, and pickups outside the")
    lines.append("January 2024 window.")
    lines.append("")
    lines.append("## Quality checks")
    lines.append("")
    lines.append("| Check | Description | Count | % of total |")
    lines.append("|---|---|---:|---:|")
    for r in rule_results:
        desc = RULE_DESCRIPTIONS.get(r.rule, "")
        pct = (100.0 * r.count / raw_rows) if (raw_rows and r.rule != "qc_row_count") else 0.0
        lines.append(f"| `{r.rule}` | {desc} | {r.count:,} | {pct:.4f}% |")
    lines.append("")

    # --- Top issues ---------------------------------------------------------
    skip_for_top = {"qc_row_count", "qc_null_counts_per_column"}
    sorted_rules = sorted(
        (r for r in rule_results if r.rule not in skip_for_top and r.count > 0),
        key=lambda r: r.count,
        reverse=True,
    )
    lines.append("## Top issues")
    lines.append("")
    if not sorted_rules:
        lines.append("_No quality issues detected._")
    else:
        for i, r in enumerate(sorted_rules[:5], 1):
            pct = 100.0 * r.count / raw_rows if raw_rows else 0.0
            lines.append(f"{i}. **`{r.rule}`** — {r.count:,} rows ({pct:.4f}%)")
    lines.append("")

    # --- Examples -----------------------------------------------------------
    lines.append("## Concrete examples")
    lines.append("")
    for r in rule_results:
        if r.examples:
            lines.append(f"### `{r.rule}`")
            lines.append("")
            lines.append("```")
            for ex in r.examples:
                lines.append(str(ex))
            lines.append("```")
            lines.append("")

    # --- Recommendations ----------------------------------------------------
    lines.append("## Recommendations")
    lines.append("")
    lines.append("1. Always filter on `tpep_dropoff_datetime > tpep_pickup_datetime` before any")
    lines.append("   duration analysis. The raw file ships with reversed timestamps.")
    lines.append("2. Drop or flag trips with `passenger_count IS NULL OR passenger_count <= 0`")
    lines.append("   when computing per-passenger metrics; they are ingestion artifacts, not real trips.")
    lines.append("3. Cap `fare_amount` at the 99.9th percentile when plotting distributions —")
    lines.append("   a handful of extreme outliers compress the rest of the histogram.")
    lines.append("4. Treat `payment_type` 0/3/4/5/6 separately from 1 (card) and 2 (cash) when")
    lines.append("   analysing tips: those categories almost never carry tip data.")
    lines.append("5. Re-run this report whenever a new TLC release is published — the upstream")
    lines.append("   schema occasionally changes (e.g. introduction of `Airport_fee` in 2024).")
    lines.append("")
    lines.append("## Sampling note")
    lines.append("")
    if parquet_path.name.endswith("_sample.parquet"):
        lines.append("> This report was generated from the **committed 5 000-row sample** under")
        lines.append("> `data/sample/`. Numbers are representative of the head of the file but")
        lines.append("> do not match the full 50 MB January 2024 release. Re-run with")
        lines.append("> `python src/download_data.py` followed by")
        lines.append("> `python src/generate_report.py` for full-file numbers.")
    else:
        lines.append("> This report was generated from the **full January 2024 file**.")
    lines.append("")

    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet", type=Path, default=None)
    ap.add_argument("--out",     type=Path, default=REPORT_PATH)
    args = ap.parse_args()

    parquet = args.parquet or (RAW_PARQUET if RAW_PARQUET.exists() else SAMPLE_PARQUET)
    if not parquet.exists():
        print(f"[generate_report] missing parquet: {parquet}", file=sys.stderr)
        return 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render(parquet), encoding="utf-8")
    print(f"[generate_report] wrote {args.out.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
