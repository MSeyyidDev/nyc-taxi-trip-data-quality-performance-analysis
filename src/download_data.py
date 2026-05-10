"""Download NYC TLC Yellow Taxi January 2024 Parquet file.

Idempotent: if the file already exists with a sane size, it is left alone.
A SHA-256 checksum + byte size are written next to the Parquet for traceability.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import requests

URL = (
    "https://d37ci6vzurychx.cloudfront.net/trip-data/"
    "yellow_tripdata_2024-01.parquet"
)
TARGET = Path(__file__).resolve().parent.parent / "data" / "raw" / "yellow_tripdata_2024-01.parquet"
MIN_SIZE_BYTES = 30 * 1024 * 1024   # ~30 MB sanity floor (real file ~50 MB)


def sha256_of(path: Path, chunk: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def download(url: str = URL, target: Path = TARGET) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)

    if target.exists() and target.stat().st_size >= MIN_SIZE_BYTES:
        size_mb = target.stat().st_size / (1024 * 1024)
        print(f"[download_data] already present: {target.name} ({size_mb:.1f} MB)")
        return target

    print(f"[download_data] downloading {url}")
    with requests.get(url, stream=True, timeout=300) as resp:
        resp.raise_for_status()
        with target.open("wb") as out:
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    out.write(chunk)

    size_mb = target.stat().st_size / (1024 * 1024)
    digest  = sha256_of(target)
    (target.with_suffix(target.suffix + ".sha256")).write_text(
        f"{digest}  {target.name}\n", encoding="utf-8"
    )
    print(f"[download_data] saved {target.name} ({size_mb:.1f} MB)")
    print(f"[download_data] sha256 = {digest}")
    return target


def main() -> int:
    try:
        download()
    except Exception as exc:
        print(f"[download_data] FAILED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
