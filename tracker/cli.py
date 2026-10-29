"""Command line entry point.

    python -m tracker                          # full catalog
    python -m tracker --max-products 100       # quick run
    python -m tracker --start-url https://books.toscrape.com/catalogue/category/books/travel_2/index.html
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
import time
from pathlib import Path

from .cleaning import to_dataframe
from .config import Settings
from .crawler import crawl
from .diff import compare
from .report import write_report
from .storage import load_latest_snapshot, save_snapshot


def build_parser() -> argparse.ArgumentParser:
    d = Settings()
    p = argparse.ArgumentParser(prog="tracker", description="Scrape a product catalog and report price changes.")
    p.add_argument("--start-url", default=d.start_url, help="Catalog or category page to start from")
    p.add_argument("--max-pages", type=int, default=d.max_pages, help="Max catalog pages to walk")
    p.add_argument("--max-products", type=int, default=d.max_products, help="Max product pages to open")
    p.add_argument("--concurrency", type=int, default=d.concurrency, help="Parallel browser tabs")
    p.add_argument("--delay", type=float, nargs=2, metavar=("MIN", "MAX"), default=(d.delay_min, d.delay_max))
    p.add_argument("--data-dir", type=Path, default=d.data_dir)
    p.add_argument("--reports-dir", type=Path, default=d.reports_dir)
    p.add_argument("--show-browser", action="store_true", help="Run with a visible browser window")
    p.add_argument("-v", "--verbose", action="store_true")
    return p


def run(settings: Settings) -> int:
    log = logging.getLogger("tracker")
    started = time.monotonic()

    previous, previous_path = load_latest_snapshot(settings.data_dir)
    records, failed = asyncio.run(crawl(settings))
    current = to_dataframe(records)
    if current.empty:
        log.error("Nothing was scraped. Check the start URL or the site layout.")
        return 1

    changes = compare(previous, current)
    snapshot = save_snapshot(current, settings.data_dir)
    report = write_report(
        current,
        changes,
        settings.reports_dir,
        source=settings.start_url,
        failed_urls=failed,
        previous_label=previous_path.stem if previous_path else None,
    )

    elapsed = time.monotonic() - started
    print()
    print(f"Done in {elapsed:.0f}s. {len(current)} products, {len(failed)} failed pages.")
    if previous_path is None:
        print("First run: saved a baseline. Next run will show what changed.")
    else:
        for label, count in changes.counts().items():
            print(f"  {label:<20} {count}")
    print(f"Snapshot: {snapshot}")
    print(f"Report:   {report}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )
    settings = Settings(
        start_url=args.start_url,
        max_pages=args.max_pages,
        max_products=args.max_products,
        concurrency=args.concurrency,
        delay_min=min(args.delay),
        delay_max=max(args.delay),
        data_dir=args.data_dir,
        reports_dir=args.reports_dir,
        headless=not args.show_browser,
    )
    return run(settings)


if __name__ == "__main__":
    sys.exit(main())
