"""Compare this run with the previous one.

This is the part a business owner actually cares about: not "here are 1,000
prices" but "these 12 went up, these 5 went down, these 3 are new".
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

KEY = "upc"


@dataclass
class Changes:
    price_up: pd.DataFrame
    price_down: pd.DataFrame
    new: pd.DataFrame
    removed: pd.DataFrame
    out_of_stock: pd.DataFrame
    back_in_stock: pd.DataFrame

    def counts(self) -> dict[str, int]:
        return {
            "Price went up": len(self.price_up),
            "Price went down": len(self.price_down),
            "New products": len(self.new),
            "Removed products": len(self.removed),
            "Went out of stock": len(self.out_of_stock),
            "Back in stock": len(self.back_in_stock),
        }

    @property
    def total(self) -> int:
        return sum(self.counts().values())


def _price_moves(merged: pd.DataFrame) -> pd.DataFrame:
    moved = merged[
        merged["price_old"].notna() & merged["price_new"].notna() & (merged["price_old"] != merged["price_new"])
    ].copy()
    moved["change"] = (moved["price_new"] - moved["price_old"]).round(2)
    moved["change_pct"] = (moved["change"] / moved["price_old"] * 100).round(1)
    cols = ["title", "category", "price_old", "price_new", "change", "change_pct", "url"]
    return moved[cols]


def compare(previous: pd.DataFrame | None, current: pd.DataFrame) -> Changes:
    """Return what changed between two snapshots.

    No previous snapshot means this is the baseline run: nothing to compare yet,
    so every change list is empty (not "1,000 new products").
    """
    empty = current.iloc[0:0]
    if previous is None or previous.empty:
        return Changes(
            price_up=pd.DataFrame(),
            price_down=pd.DataFrame(),
            new=empty.copy(),
            removed=empty.copy(),
            out_of_stock=empty.copy(),
            back_in_stock=empty.copy(),
        )

    merged = previous.merge(current, on=KEY, how="outer", suffixes=("_old", "_new"), indicator=True)
    both = merged[merged["_merge"] == "both"].copy()
    # Title/category/url come from the latest run.
    for col in ("title", "category", "url"):
        both[col] = both[f"{col}_new"]

    moves = _price_moves(both)
    price_up = moves[moves["change"] > 0].sort_values("change_pct", ascending=False).reset_index(drop=True)
    price_down = moves[moves["change"] < 0].sort_values("change_pct").reset_index(drop=True)

    new_keys = merged.loc[merged["_merge"] == "right_only", KEY]
    gone_keys = merged.loc[merged["_merge"] == "left_only", KEY]
    new = current[current[KEY].isin(new_keys)].reset_index(drop=True)
    removed = previous[previous[KEY].isin(gone_keys)].reset_index(drop=True)

    was_in = both["in_stock_old"].astype(bool)
    now_in = both["in_stock_new"].astype(bool)
    stock_cols = ["title", "category", "price_new", "url"]
    out_of_stock = both[was_in & ~now_in][stock_cols].rename(columns={"price_new": "price"}).reset_index(drop=True)
    back_in_stock = both[~was_in & now_in][stock_cols].rename(columns={"price_new": "price"}).reset_index(drop=True)

    return Changes(price_up, price_down, new, removed, out_of_stock, back_in_stock)
