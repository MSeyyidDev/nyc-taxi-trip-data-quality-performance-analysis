"""Build a small, committable Parquet sample from the raw file.

Picks the first 5000 rows of the raw Parquet and writes a Snappy-compressed
file under ``data/sample/``. Intended to keep the GitHub repo small while
still letting CI exercise the full pipeline end-to-end.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pyarrow.parquet as pq

ROOT     = Path(__file__).resolve().parent.parent
RAW      = ROOT / "data" / "raw"    / "yellow_tripdata_2024-01.parquet"
SAMPLE   = ROOT / "data" / "sample" / "yellow_tripdata_2024-01_sample.parquet"
N_ROWS   = 5000


def main() -> int:
    if not RAW.exists():
        print(f"[make_sample] missing raw file: {RAW}", file=sys.stderr)
        print("[make_sample] run `python src/download_data.py` first.", file=sys.stderr)
        return 1

    SAMPLE.parent.mkdir(parents=True, exist_ok=True)

    pf = pq.ParquetFile(RAW)
    batch = next(pf.iter_batches(batch_size=N_ROWS))
    table = batch.to_pandas().head(N_ROWS)

    import pyarrow as pa
    pa_table = pa.Table.from_pandas(table, preserve_index=False)
    pq.write_table(pa_table, SAMPLE, compression="snappy")

    size_kb = SAMPLE.stat().st_size / 1024
    print(f"[make_sample] wrote {SAMPLE.relative_to(ROOT)} "
          f"({len(table)} rows, {size_kb:.1f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
