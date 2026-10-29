"""Turn raw HTML into plain dictionaries.

Parsing is kept separate from fetching on purpose: these functions take HTML
and return data, so they can be unit tested on saved pages without a browser
or a network connection. If the site changes its layout, this is the only file
that needs updating.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urljoin

from bs4 import BeautifulSoup


@dataclass(frozen=True)
class ListingPage:
    product_urls: list[str]
    next_url: str | None


def _text(node) -> str:
    return node.get_text(" ", strip=True) if node is not None else ""


def parse_listing(html: str, page_url: str) -> ListingPage:
    """Read a catalog page: product links plus the link to the next page."""
    soup = BeautifulSoup(html, "html.parser")

    product_urls: list[str] = []
    for card in soup.select("article.product_pod"):
        link = card.select_one("h3 a[href]") or card.select_one("a[href]")
        if link is None:
            continue
        product_urls.append(urljoin(page_url, link["href"]))

    next_link = soup.select_one("li.next a[href]")
    next_url = urljoin(page_url, next_link["href"]) if next_link else None

    # Keep order, drop duplicates.
    seen: set[str] = set()
    unique = [u for u in product_urls if not (u in seen or seen.add(u))]
    return ListingPage(product_urls=unique, next_url=next_url)


def parse_product(html: str, url: str) -> dict:
    """Read a product page into raw text fields. Cleaning happens later."""
    soup = BeautifulSoup(html, "html.parser")
    main = soup.select_one("div.product_main") or soup

    # Specs table: <tr><th>UPC</th><td>...</td></tr>
    specs: dict[str, str] = {}
    for row in soup.select("table.table-striped tr"):
        key, value = row.select_one("th"), row.select_one("td")
        if key is not None and value is not None:
            specs[_text(key)] = _text(value)

    # Breadcrumb: Home > Books > <Category> > <Title>
    crumbs = [_text(a) for a in soup.select("ul.breadcrumb li a")]
    category = crumbs[2] if len(crumbs) >= 3 else ""

    rating_node = main.select_one("p.star-rating")
    rating_word = ""
    if rating_node is not None:
        classes = [c for c in rating_node.get("class", []) if c != "star-rating"]
        rating_word = classes[0] if classes else ""

    return {
        "upc": specs.get("UPC", ""),
        "title": _text(main.select_one("h1")),
        "category": category,
        "price_raw": _text(main.select_one("p.price_color")) or specs.get("Price (incl. tax)", ""),
        "availability_raw": _text(main.select_one("p.availability")) or specs.get("Availability", ""),
        "rating_raw": rating_word,
        "reviews_raw": specs.get("Number of reviews", ""),
        "url": url,
    }
