"""Save each run as a dated CSV snapshot so the next run has something to compare with."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

DTYPES = {
    "upc": "string",
    "title": "string",
    "category": "string",
    "price": "float64",
    "currency": "string",
    "stock_count": "Int64",
    "rating": "Int64",
    "reviews": "Int64",
    "url": "string",
    "scraped_at": "string",
}


def snapshots_dir(data_dir: Path) -> Path:
    path = data_dir / "snapshots"
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_snapshot(df: pd.DataFrame, data_dir: Path, when: datetime | None = None) -> Path:
    stamp = (when or datetime.now()).strftime("%Y-%m-%d_%H%M%S")
    folder = snapshots_dir(data_dir)
    path = folder / f"{stamp}.csv"
    n = 1
    while path.exists():  # two runs in the same second must not overwrite each other
        path = folder / f"{stamp}_{n}.csv"
        n += 1
    df.to_csv(path, index=False)
    return path


def list_snapshots(data_dir: Path) -> list[Path]:
    return sorted(snapshots_dir(data_dir).glob("*.csv"))


def load_snapshot(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=DTYPES)
    df["in_stock"] = df["in_stock"].astype(str).str.lower().isin({"true", "1"})
    return df


def load_latest_snapshot(data_dir: Path) -> tuple[pd.DataFrame | None, Path | None]:
    snaps = list_snapshots(data_dir)
    if not snaps:
        return None, None
    return load_snapshot(snaps[-1]), snaps[-1]
