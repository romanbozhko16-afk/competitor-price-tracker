from tracker.parsers import parse_listing, parse_product


def test_listing_home_page_links_and_next(v1_root):
    html = (v1_root / "index.html").read_text(encoding="utf-8")
    page = parse_listing(html, "https://shop.test/index.html")
    assert len(page.product_urls) == 10
    assert page.product_urls[0] == "https://shop.test/catalogue/book-number-1_1001/index.html"
    assert page.next_url == "https://shop.test/catalogue/page-2.html"


def test_listing_inner_page_resolves_relative_links(v1_root):
    html = (v1_root / "catalogue" / "page-2.html").read_text(encoding="utf-8")
    page = parse_listing(html, "https://shop.test/catalogue/page-2.html")
    assert page.product_urls[0] == "https://shop.test/catalogue/book-number-11_1011/index.html"
    assert page.next_url == "https://shop.test/catalogue/page-3.html"


def test_listing_last_page_has_no_next(v1_root):
    html = (v1_root / "catalogue" / "page-3.html").read_text(encoding="utf-8")
    assert parse_listing(html, "https://shop.test/catalogue/page-3.html").next_url is None


def test_product_fields(v1_root):
    html = (v1_root / "catalogue" / "book-number-3_1003" / "index.html").read_text(encoding="utf-8")
    rec = parse_product(html, "https://shop.test/x")
    assert rec["upc"] == "upc0003"
    assert rec["title"] == "Book Number 3"
    assert rec["category"] == "Travel"
    assert rec["price_raw"] == "£17.11"
    assert rec["availability_raw"] == "In stock (8 available)"
    assert rec["rating_raw"] == "Four"
    assert rec["reviews_raw"] == "3"


def test_product_missing_parts_do_not_crash():
    rec = parse_product("<html><body><h1>Only a title</h1></body></html>", "u")
    assert rec["title"] == "Only a title"
    assert rec["price_raw"] == "" and rec["upc"] == "" and rec["category"] == ""
