"""DEMO ONLY: fake a "last week" snapshot so the change report has something to show.

books.toscrape.com is a practice site and its prices never change, so two real
runs a week apart would always report "no changes". This script takes your
latest real snapshot, nudges a few prices and stock levels, removes a couple
of products and saves the result as an older snapshot. Run the tracker again
afterwards and the report shows price increases, drops, new and removed items.

On a real client site you never need this: the weekly run compares real data.

    python -m tracker --max-products 100
    python scripts/simulate_last_week.py
    python -m tracker --max-products 100
"""

from __future__ import annotations

import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tracker.storage import list_snapshots, load_snapshot, snapshots_dir  # noqa: E402


def main(data_dir: Path = Path("data"), seed: int = 7) -> None:
    snaps = list_snapshots(data_dir)
    if not snaps:
        sys.exit("No snapshot yet. Run `python -m tracker` once first.")

    rng = random.Random(seed)
    df = load_snapshot(snaps[-1])
    idx = list(df.index)
    rng.shuffle(idx)
    up, down, stock_flip, new_this_week = idx[:6], idx[6:12], idx[12:15], idx[15:17]

    # "Last week" prices were lower for items that went up, higher for items that went down.
    df.loc[up, "price"] = [round(df.at[i, "price"] / rng.uniform(1.03, 1.25), 2) for i in up]
    df.loc[down, "price"] = [round(df.at[i, "price"] * rng.uniform(1.05, 1.30), 2) for i in down]
    # Flip stock so some items show as "went out of stock" / "back in stock".
    df.loc[stock_flip, "in_stock"] = ~df.loc[stock_flip, "in_stock"].astype(bool)
    # Pretend two products are new this week (they did not exist last week)...
    last_week = df.drop(index=new_this_week)
    # ...and one product existed last week but is gone now.
    gone = df.iloc[[0]].copy()
    gone["upc"] = "demo-removed-0001"
    gone["title"] = "Discontinued Title (demo)"
    last_week = pd.concat([last_week, gone], ignore_index=True)

    stamp = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d_%H%M%S")
    out = snapshots_dir(data_dir) / f"{stamp}.csv"
    last_week.to_csv(out, index=False)

    # The tracker compares with the newest snapshot, so move the real one out of the way.
    archived = snaps[-1].with_suffix(".csv.real")
    snaps[-1].rename(archived)
    print(f"Saved simulated last-week snapshot: {out}")
    print(f"Moved real snapshot aside: {archived}")
    print("Now run the tracker again to see the change report.")


if __name__ == "__main__":
    main()
