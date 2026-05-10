"""Generate every PNG figure used by the README and report.

All charts are produced from the cleaned ``trips_clean`` view so figures
match the numbers in ``data_quality_report.md``.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.db import (
    PROJECT_ROOT,
    RAW_PARQUET,
    SAMPLE_PARQUET,
    bootstrap_views,
    open_duckdb,
    read_named_sql,
)

FIG_DIR = PROJECT_ROOT / "reports" / "figures"

PAYMENT_TYPE_LABELS = {
    0: "Flex Fare",
    1: "Credit card",
    2: "Cash",
    3: "No charge",
    4: "Dispute",
    5: "Unknown",
    6: "Voided trip",
}


def _save(fig, name: str) -> Path:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    out = FIG_DIR / name
    fig.savefig(out, dpi=120, bbox_inches="tight")
    plt.close(fig)
    print(f"[generate_figures] wrote {out.relative_to(PROJECT_ROOT)}")
    return out


def _bar(labels: Iterable, values: Iterable, title: str, ylabel: str, fname: str,
         rotation: int = 0, color: str = "#3a86ff") -> Path:
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(list(map(str, labels)), list(values), color=color, edgecolor="white")
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if rotation:
        plt.setp(ax.get_xticklabels(), rotation=rotation, ha="right")
    return _save(fig, fname)


def make_all(parquet_path: Path) -> list[Path]:
    con = open_duckdb()
    bootstrap_views(con, parquet_path)
    queries = read_named_sql("analysis_queries.sql")
    written: list[Path] = []

    # --- Fare distribution ---------------------------------------------------
    df = con.execute(queries["fare_distribution_buckets"]).fetchdf()
    written.append(_bar(df["bucket"], df["trips"],
                        "Fare distribution (USD buckets)",
                        "Trips", "fare_distribution.png"))

    # --- Trip-distance distribution -----------------------------------------
    df = con.execute(queries["trip_distance_distribution_buckets"]).fetchdf()
    written.append(_bar(df["bucket"], df["trips"],
                        "Trip distance distribution (miles)",
                        "Trips", "trip_distance_distribution.png",
                        color="#06d6a0"))

    # --- Tip by payment type -------------------------------------------------
    df = con.execute(queries["tip_amount_by_payment_type"]).fetchdf()
    df["label"] = df["payment_type"].map(PAYMENT_TYPE_LABELS).fillna(
        df["payment_type"].astype(str))
    written.append(_bar(df["label"], df["avg_tip"],
                        "Average tip by payment type",
                        "Average tip (USD)",
                        "tip_by_payment_type.png",
                        rotation=20,
                        color="#ffbe0b"))

    # --- Avg fare by hour of day --------------------------------------------
    df = con.execute(queries["avg_fare_by_hour_of_day"]).fetchdf()
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(df["pickup_hour"], df["avg_fare"], marker="o",
            color="#ef476f", linewidth=2)
    ax.set_title("Average fare by hour of day", fontsize=13, fontweight="bold")
    ax.set_xlabel("Hour of day")
    ax.set_ylabel("Average fare (USD)")
    ax.set_xticks(range(0, 24))
    ax.grid(linestyle=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    written.append(_save(fig, "avg_fare_by_hour_of_day.png"))

    # --- Revenue per day -----------------------------------------------------
    df = con.execute(queries["revenue_per_day"]).fetchdf()
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(df["pickup_day"], df["revenue"], marker="o",
            color="#1d3557", linewidth=2)
    ax.set_title("Total revenue per day (USD)", fontsize=13, fontweight="bold")
    ax.set_ylabel("Revenue (USD)")
    ax.grid(linestyle=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    written.append(_save(fig, "revenue_per_day.png"))

    # --- Trip duration outliers (boxplot of durations) ----------------------
    df = con.execute(
        "SELECT trip_duration_minutes FROM trips_clean "
        "WHERE trip_duration_minutes > 0 AND trip_duration_minutes < 120"
    ).fetchdf()
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.boxplot(df["trip_duration_minutes"], vert=False, showfliers=True,
               patch_artist=True,
               boxprops=dict(facecolor="#bde0fe", edgecolor="#1d3557"),
               medianprops=dict(color="#e63946", linewidth=2))
    ax.set_title("Trip duration distribution (minutes, cleaned)",
                 fontsize=13, fontweight="bold")
    ax.set_xlabel("Duration (minutes)")
    ax.set_yticks([])
    ax.grid(axis="x", linestyle=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    written.append(_save(fig, "trip_duration_outliers.png"))

    # --- Top pickup zones (bonus) -------------------------------------------
    df = con.execute(queries["top_pickup_zones"]).fetchdf()
    written.append(_bar(df["PULocationID"], df["trips"],
                        "Top 20 pickup zones (PULocationID)",
                        "Trips",
                        "top_pickup_zones.png",
                        rotation=45,
                        color="#9d4edd"))
    return written


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet", type=Path, default=None)
    args = ap.parse_args()

    parquet = args.parquet or (RAW_PARQUET if RAW_PARQUET.exists() else SAMPLE_PARQUET)
    if not parquet.exists():
        print(f"[generate_figures] missing parquet: {parquet}", file=sys.stderr)
        return 1

    figs = make_all(parquet)
    print(f"[generate_figures] {len(figs)} figures written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
