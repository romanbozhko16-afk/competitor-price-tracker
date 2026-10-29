"""A tiny offline copy of a books.toscrape.com-style shop for tests.

The HTML mirrors the real site's structure (product_pod cards, li.next pager,
breadcrumb, specs table), so the crawler and parsers are tested end to end
without touching the internet. `version=2` changes some prices and stock to
test change detection.
"""

from __future__ import annotations

from pathlib import Path

RATINGS = ["One", "Two", "Three", "Four", "Five"]
CATEGORIES = ["Travel", "Mystery", "Poetry"]
PER_PAGE = 10


def _products(version: int) -> list[dict]:
    items = []
    for i in range(1, 24):  # 23 products -> 3 catalog pages
        price = round(10 + i * 2.37, 2)
        stock = 0 if i == 7 else 5 + i
        items.append(
            {
                "id": i,
                "slug": f"book-number-{i}_{1000 + i}",
                "title": f"Book Number {i}",
                "upc": f"upc{i:04d}",
                "category": CATEGORIES[i % 3],
                "price": price,
                "stock": stock,
                "rating": RATINGS[i % 5],
                "reviews": i % 4,
            }
        )
    if version == 2:
        items[0]["price"] = round(items[0]["price"] * 1.2, 2)  # Book 1 up 20%
        items[1]["price"] = round(items[1]["price"] * 0.9, 2)  # Book 2 down 10%
        items[6]["stock"] = 3  # Book 7 back in stock
        items[9]["stock"] = 0  # Book 10 out of stock
        del items[22]  # Book 23 removed
        items.append(
            {
                "id": 99,
                "slug": "brand-new-book_1099",
                "title": "Brand New Book",
                "upc": "upc0099",
                "category": "Travel",
                "price": 19.99,
                "stock": 4,
                "rating": "Five",
                "reviews": 0,
            }
        )
    return items


def _card(p: dict, href: str) -> str:
    stock = "In stock" if p["stock"] else "Out of stock"
    return f"""
<li class="col-xs-6 col-sm-4 col-md-3 col-lg-3">
  <article class="product_pod">
    <div class="image_container"><a href="{href}"><img src="media/x.jpg" alt="{p['title']}" class="thumbnail"></a></div>
    <p class="star-rating {p['rating']}"><i class="icon-star"></i></p>
    <h3><a href="{href}" title="{p['title']}">{p['title'][:20]}...</a></h3>
    <div class="product_price">
      <p class="price_color">£{p['price']:.2f}</p>
      <p class="instock availability"><i class="icon-ok"></i> {stock}</p>
    </div>
  </article>
</li>"""


def _listing(cards: list[str], next_href: str | None) -> str:
    pager = f'<ul class="pager"><li class="next"><a href="{next_href}">next</a></li></ul>' if next_href else ""
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>All products | Books to Scrape</title></head>
<body><div class="page_inner"><section><ol class="row">{''.join(cards)}</ol>{pager}</section></div></body></html>"""


def _product(p: dict) -> str:
    availability = f"In stock ({p['stock']} available)" if p["stock"] else "Out of stock"
    # One product uses the broken-encoding pound sign seen when sites are read with the wrong charset.
    pound = "Â£" if p["id"] == 5 else "£"
    cat_slug = p["category"].lower()
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{p['title']}</title></head><body>
<ul class="breadcrumb">
  <li><a href="../../index.html">Home</a></li>
  <li><a href="../category/books_1/index.html">Books</a></li>
  <li><a href="../category/books/{cat_slug}_2/index.html">{p['category']}</a></li>
  <li class="active">{p['title']}</li>
</ul>
<article class="product_page"><div class="row">
  <div class="col-sm-6 product_main">
    <h1>{p['title']}</h1>
    <p class="price_color">{pound}{p['price']:.2f}</p>
    <p class="instock availability"><i class="icon-ok"></i>
      {availability}
    </p>
    <p class="star-rating {p['rating']}"><i class="icon-star"></i></p>
  </div>
</div>
<table class="table table-striped">
  <tr><th>UPC</th><td>{p['upc']}</td></tr>
  <tr><th>Product Type</th><td>Books</td></tr>
  <tr><th>Price (excl. tax)</th><td>£{p['price']:.2f}</td></tr>
  <tr><th>Price (incl. tax)</th><td>£{p['price']:.2f}</td></tr>
  <tr><th>Tax</th><td>£0.00</td></tr>
  <tr><th>Availability</th><td>{availability}</td></tr>
  <tr><th>Number of reviews</th><td>{p['reviews']}</td></tr>
</table></article></body></html>"""


def build_site(root: Path, version: int = 1) -> Path:
    """Write the mock shop into `root`. Returns root."""
    items = _products(version)
    catalogue = root / "catalogue"
    catalogue.mkdir(parents=True, exist_ok=True)

    pages = [items[i : i + PER_PAGE] for i in range(0, len(items), PER_PAGE)]
    for n, page_items in enumerate(pages, start=1):
        last = n == len(pages)
        if n == 1:  # home page lives at the root, like the real site
            cards = [_card(p, f"catalogue/{p['slug']}/index.html") for p in page_items]
            html = _listing(cards, None if last else "catalogue/page-2.html")
            (root / "index.html").write_text(html, encoding="utf-8")
        else:
            cards = [_card(p, f"{p['slug']}/index.html") for p in page_items]
            html = _listing(cards, None if last else f"page-{n + 1}.html")
            (catalogue / f"page-{n}.html").write_text(html, encoding="utf-8")

    for p in items:
        product_dir = catalogue / p["slug"]
        product_dir.mkdir(parents=True, exist_ok=True)
        (product_dir / "index.html").write_text(_product(p), encoding="utf-8")
    return root
