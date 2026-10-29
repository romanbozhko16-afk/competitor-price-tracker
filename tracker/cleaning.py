"""Turn messy scraped text into a clean, typed table.

Raw page text looks like "£51.77", "In stock (22 available)" or a star rating
written as the word "Three". Here it becomes numbers you can sort, filter and
chart in Excel.
"""

from __future__ import annotations

import re

import pandas as pd

RATING_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}

COLUMNS = [
    "upc",
    "title",
    "category",
    "price",
    "currency",
    "in_stock",
    "stock_count",
    "rating",
    "reviews",
    "url",
    "scraped_at",
]

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_CURRENCY = re.compile(r"[£$€¥₴]")


def parse_price(text: str) -> float | None:
    """'£51.77' -> 51.77, 'Â£1,299.00' -> 1299.0, '' -> None."""
    if not text:
        return None
    cleaned = text.replace(",", "") if re.search(r"\d,\d{3}", text) else text.replace(",", ".")
    match = _NUMBER.search(cleaned)
    return round(float(match.group()), 2) if match else None


def parse_currency(text: str) -> str:
    match = _CURRENCY.search(text or "")
    return {"£": "GBP", "$": "USD", "€": "EUR", "¥": "JPY", "₴": "UAH"}.get(match.group(), "") if match else ""


def parse_stock(text: str) -> tuple[bool, int | None]:
    """'In stock (22 available)' -> (True, 22); 'Out of stock' -> (False, 0)."""
    lowered = (text or "").lower()
    if not lowered:
        return False, None
    if "out of stock" in lowered or "unavailable" in lowered:
        return False, 0
    match = re.search(r"(\d+)\s*available", lowered)
    count = int(match.group(1)) if match else None
    return ("in stock" in lowered or bool(count)), count


def parse_rating(text: str) -> int | None:
    text = (text or "").strip().lower()
    if text.isdigit():
        return int(text)
    return RATING_WORDS.get(text)


def to_dataframe(records: list[dict]) -> pd.DataFrame:
    """Raw scraped dicts -> clean DataFrame with fixed columns and types."""
    rows = []
    for rec in records:
        in_stock, stock_count = parse_stock(rec.get("availability_raw", ""))
        reviews = re.sub(r"\D", "", rec.get("reviews_raw", "") or "")
        rows.append(
            {
                "upc": (rec.get("upc") or "").strip() or rec.get("url", ""),
                "title": " ".join((rec.get("title") or "").split()),
                "category": (rec.get("category") or "").strip(),
                "price": parse_price(rec.get("price_raw", "")),
                "currency": parse_currency(rec.get("price_raw", "")),
                "in_stock": in_stock,
                "stock_count": stock_count,
                "rating": parse_rating(rec.get("rating_raw", "")),
                "reviews": int(reviews) if reviews else None,
                "url": rec.get("url", ""),
                "scraped_at": rec.get("scraped_at", ""),
            }
        )

    df = pd.DataFrame(rows, columns=COLUMNS)
    if df.empty:
        return df

    df = df.astype({"stock_count": "Int64", "rating": "Int64", "reviews": "Int64"})
    # Same product scraped twice (e.g. listed in two places): keep the first.
    df = df.drop_duplicates(subset="upc", keep="first")
    return df.sort_values(["category", "title"], kind="stable").reset_index(drop=True)
