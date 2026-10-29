# Competitor Price Tracker

A Python scraper that walks an online store's catalog, collects every product's price, stock and rating, compares it with the previous run and builds an Excel report of what changed. It runs on its own every week through GitHub Actions.

**The question it answers:** *"What did my competitors change this week?"* Instead of a dump of 1,000 prices, you get a short list: these went up, these went down, these are new, these disappeared, these sold out.

The demo target is [books.toscrape.com](https://books.toscrape.com), a sandbox store built for scraping practice. Pointing it at another shop means changing one file (`tracker/parsers.py`).

## What the report looks like

Summary sheet:

![Summary sheet](docs/summary.png)

Price changes, sorted by how much they moved (red: competitor got more expensive, green: cheaper):

![Price changes sheet](docs/price_changes.png)

*Products and current prices are real data from a full run on books.toscrape.com (1,000 books, 50 categories, 0 failed pages). Because the sandbox never changes its prices, the "last week" side of the comparison was generated with `scripts/simulate_last_week.py`.*

The workbook has these sheets: **Summary**, **Price changes**, **New products**, **Removed products**, **Stock changes**, **By category**, **All products**, and **Failed pages** if any page could not be loaded. Every row links back to the product page.

## How it works

```
catalog pages ──► product links ──► product pages (4 tabs in parallel)
                                              │
                                   parse HTML (BeautifulSoup)
                                              │
                         clean: "£51.77" → 51.77, "In stock (22 available)" → 22
                                              │
                    compare with last week's snapshot (data/snapshots/*.csv)
                                              │
                                   Excel report (reports/*.xlsx)
```

| Part | File | What it does |
|---|---|---|
| Fetching | `tracker/crawler.py` | Headless Chromium via Playwright, so JavaScript-rendered prices work too. Blocks images and fonts for speed, retries timeouts and 5xx errors with backoff, waits a random 0.3 to 0.8 s between requests to stay polite. |
| Parsing | `tracker/parsers.py` | Pure functions: HTML in, dict out. The only file to change for a different site. |
| Cleaning | `tracker/cleaning.py` | Prices with any currency symbol, thousands separators or broken encoding (`Â£`), stock counts, star ratings written as words, duplicate products. |
| Change detection | `tracker/diff.py` | Price up/down with % change, new, removed, out of stock, back in stock. |
| Report | `tracker/report.py` | Formatted Excel: frozen headers, filters, currency formats, colored changes, clickable links, print-ready. |
| Schedule | `.github/workflows/weekly-run.yml` | Every Monday: scrape, save the snapshot, commit `reports/latest.xlsx`. |

## Run it yourself

```bash
git clone https://github.com/romanbozhko16-afk/competitor-price-tracker.git
cd competitor-price-tracker
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium

python -m tracker --max-products 100                 # quick run, about a minute
python -m tracker                                    # whole catalog (1,000 products)
```

Useful options:

```bash
python -m tracker --start-url https://books.toscrape.com/catalogue/category/books/travel_2/index.html   # one category
python -m tracker --concurrency 2 --delay 1 2       # slower and gentler
python -m tracker --show-browser                    # watch the browser work
```

The first run saves a baseline. Every run after that compares against the previous one.

### Seeing the change report on the demo site

The sandbox store never changes its prices, so two real runs always report "no changes". To see what a real week looks like:

```bash
python -m tracker --max-products 100
python scripts/simulate_last_week.py      # DEMO ONLY: fakes an older snapshot with different prices
python -m tracker --max-products 100
```

On a real store you don't need this; the weekly run compares real data.

## Tests

```bash
pytest -v
```

25 tests. Parsing, cleaning and change detection are tested on saved HTML. The end-to-end tests start a small local copy of the shop, run the real browser against it twice (with prices, stock and products changed in between) and check the finished Excel file, including what happens when a product page is missing.

## Adapting it to another store

1. Update the CSS selectors in `tracker/parsers.py` (listing cards, next-page link, price, stock, title).
2. Add a saved page of the new site to the tests.
3. Set the start URL in `tracker/config.py` or pass `--start-url`.

Results can also go to Google Sheets, a database or a Slack/email alert instead of Excel; the report step is separate from the scraping.

---

Built by Roman B. · Python automation and web scraping · available on Upwork
