from tracker.cleaning import to_dataframe
from tracker.diff import compare


def _rec(upc, price, stock="In stock (5 available)", title=None):
    return {
        "upc": upc,
        "title": title or f"Item {upc}",
        "category": "C",
        "price_raw": f"£{price}",
        "availability_raw": stock,
        "rating_raw": "One",
        "reviews_raw": "0",
        "url": f"https://shop.test/{upc}",
    }


def test_first_run_everything_is_new():
    cur = to_dataframe([_rec("a", 10)])
    ch = compare(None, cur)
    assert len(ch.new) == 1 and ch.price_up.empty and ch.removed.empty


def test_detects_every_kind_of_change():
    prev = to_dataframe([
        _rec("up", 10), _rec("down", 20), _rec("same", 5),
        _rec("gone", 7), _rec("oos", 8), _rec("back", 9, stock="Out of stock"),
    ])
    cur = to_dataframe([
        _rec("up", 12), _rec("down", 15), _rec("same", 5),
        _rec("oos", 8, stock="Out of stock"), _rec("back", 9), _rec("fresh", 3),
    ])
    ch = compare(prev, cur)

    assert ch.price_up["title"].tolist() == ["Item up"]
    assert ch.price_up.iloc[0]["change"] == 2.0 and ch.price_up.iloc[0]["change_pct"] == 20.0
    assert ch.price_down["title"].tolist() == ["Item down"]
    assert ch.price_down.iloc[0]["change_pct"] == -25.0
    assert ch.new["upc"].tolist() == ["fresh"]
    assert ch.removed["upc"].tolist() == ["gone"]
    assert ch.out_of_stock["title"].tolist() == ["Item oos"]
    assert ch.back_in_stock["title"].tolist() == ["Item back"]
    assert ch.total == 6


def test_no_changes():
    df = to_dataframe([_rec("a", 1), _rec("b", 2)])
    assert compare(df, df.copy()).total == 0
