import pytest

from tracker.cleaning import parse_currency, parse_price, parse_rating, parse_stock, to_dataframe


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("£51.77", 51.77),
        ("Â£51.77", 51.77),  # broken encoding
        ("$1,299.00", 1299.0),  # thousands separator
        ("12,50 €", 12.5),  # decimal comma
        ("", None),
        ("Call for price", None),
    ],
)
def test_parse_price(raw, expected):
    assert parse_price(raw) == expected


def test_parse_currency():
    assert parse_currency("Â£51.77") == "GBP"
    assert parse_currency("$5") == "USD"
    assert parse_currency("5") == ""


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("In stock (22 available)", (True, 22)),
        ("In stock", (True, None)),
        ("Out of stock", (False, 0)),
        ("", (False, None)),
    ],
)
def test_parse_stock(raw, expected):
    assert parse_stock(raw) == expected


def test_parse_rating():
    assert parse_rating("Three") == 3
    assert parse_rating("5") == 5
    assert parse_rating("bad") is None


def test_to_dataframe_cleans_and_dedupes():
    rec = {
        "upc": "a1",
        "title": "  Some   Book ",
        "category": "Travel",
        "price_raw": "Â£10.00",
        "availability_raw": "In stock (3 available)",
        "rating_raw": "Two",
        "reviews_raw": "0",
        "url": "u1",
    }
    df = to_dataframe([rec, dict(rec, url="u2")])
    assert len(df) == 1
    row = df.iloc[0]
    assert row["title"] == "Some Book"
    assert row["price"] == 10.0 and row["currency"] == "GBP"
    assert bool(row["in_stock"]) and row["stock_count"] == 3
    assert row["rating"] == 2 and row["reviews"] == 0


def test_to_dataframe_empty():
    assert to_dataframe([]).empty
