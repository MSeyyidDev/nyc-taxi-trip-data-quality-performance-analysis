"""DuckDB helpers shared across pipeline scripts."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Optional

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SQL_DIR      = PROJECT_ROOT / "sql"
RAW_PARQUET  = PROJECT_ROOT / "data" / "raw"     / "yellow_tripdata_2024-01.parquet"
SAMPLE_PARQUET = PROJECT_ROOT / "data" / "sample" / "yellow_tripdata_2024-01_sample.parquet"


def open_duckdb(path: Optional[Path] = None) -> duckdb.DuckDBPyConnection:
    """Open a DuckDB connection. ``path=None`` returns an in-memory database."""
    if path is None:
        return duckdb.connect()
    return duckdb.connect(str(path))


def parse_named_sql(sql_text: str) -> Dict[str, str]:
    """Split a SQL file by ``-- name: <id>`` markers.

    Returns a dict ``{name: sql_block}``. Blocks before the first marker are
    discarded so license headers do not leak into the dictionary.
    """
    blocks: Dict[str, str] = {}
    current: Optional[str] = None
    buf: list[str] = []
    name_re = re.compile(r"^\s*--\s*name:\s*(\S+)\s*$")

    for line in sql_text.splitlines():
        m = name_re.match(line)
        if m:
            if current is not None:
                blocks[current] = "\n".join(buf).strip()
            current = m.group(1)
            buf = []
        else:
            if current is not None:
                buf.append(line)

    if current is not None:
        blocks[current] = "\n".join(buf).strip()

    # Strip empty blocks (file might end with a trailing marker).
    return {k: v for k, v in blocks.items() if v}


def read_named_sql(filename: str) -> Dict[str, str]:
    """Read a SQL file from the project ``sql/`` folder and parse it."""
    return parse_named_sql((SQL_DIR / filename).read_text(encoding="utf-8"))


def execute_sql_file(
    con: duckdb.DuckDBPyConnection,
    filename: str,
    parquet_path: Path,
) -> None:
    """Execute every block in a SQL file. ``?`` is replaced by ``parquet_path``.

    DuckDB does not let prepared parameters appear inside ``read_parquet()`` in
    a ``CREATE VIEW`` statement, so we interpolate the path string after
    escaping single quotes.
    """
    safe_path = str(parquet_path).replace("'", "''")
    blocks = read_named_sql(filename)
    for name, sql in blocks.items():
        if "?" in sql:
            sql = sql.replace("?", f"'{safe_path}'")
        con.execute(sql)


def bootstrap_views(
    con: duckdb.DuckDBPyConnection,
    parquet_path: Path,
) -> None:
    """Create ``trips`` and ``trips_clean`` views on top of a Parquet file."""
    execute_sql_file(con, "create_tables.sql", parquet_path)
