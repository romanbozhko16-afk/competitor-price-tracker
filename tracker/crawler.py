"""Fetch pages with a real headless browser (Playwright).

Why a browser and not plain HTTP requests: many shops render prices with
JavaScript, and a browser sees the page exactly like a customer does. To keep
it fast, images, fonts and stylesheets are blocked; only the HTML is loaded.
"""

from __future__ import annotations

import asyncio
import logging
import random
from datetime import datetime, timezone

from playwright.async_api import Browser, BrowserContext, Page, Route, async_playwright
from playwright.async_api import Error as PlaywrightError

from .config import Settings
from .parsers import parse_listing, parse_product

log = logging.getLogger(__name__)

BLOCKED_RESOURCES = {"image", "media", "font", "stylesheet"}
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/128.0 Safari/537.36 price-tracker-demo"
)


class FetchError(RuntimeError):
    """A page could not be loaded after all retries."""


async def _block_heavy(route: Route) -> None:
    if route.request.resource_type in BLOCKED_RESOURCES:
        await route.abort()
    else:
        await route.continue_()


async def _polite_pause(settings: Settings) -> None:
    await asyncio.sleep(random.uniform(settings.delay_min, settings.delay_max))


async def fetch_html(page: Page, url: str, settings: Settings) -> str:
    """Open a URL and return its HTML, retrying timeouts and 5xx errors."""
    last_error: Exception | None = None
    for attempt in range(1, settings.retries + 1):
        try:
            response = await page.goto(url, wait_until="domcontentloaded", timeout=settings.timeout_ms)
            status = response.status if response is not None else 0
            if status == 404:
                raise FetchError(f"404 Not Found: {url}")  # retrying won't help
            if status >= 500 or status == 429:
                raise PlaywrightError(f"HTTP {status}")
            return await page.content()
        except FetchError:
            raise
        except PlaywrightError as exc:  # timeouts, network errors, 5xx
            last_error = exc
            wait = 2 ** (attempt - 1)
            log.warning("Attempt %d/%d failed for %s (%s). Retrying in %ss", attempt, settings.retries, url, exc, wait)
            await asyncio.sleep(wait)
    raise FetchError(f"Gave up on {url}: {last_error}")


async def collect_product_urls(page: Page, settings: Settings) -> list[str]:
    """Walk the catalog page by page and gather product links."""
    urls: list[str] = []
    next_url: str | None = settings.start_url
    pages_seen = 0
    while next_url and pages_seen < settings.max_pages and len(urls) < settings.max_products:
        html = await fetch_html(page, next_url, settings)
        listing = parse_listing(html, next_url)
        urls.extend(u for u in listing.product_urls if u not in urls)
        pages_seen += 1
        log.info("Catalog page %d: %d products so far", pages_seen, len(urls))
        next_url = listing.next_url
        if next_url:
            await _polite_pause(settings)
    return urls[: settings.max_products]


async def scrape_products(context: BrowserContext, urls: list[str], settings: Settings) -> tuple[list[dict], list[str]]:
    """Open product pages in parallel tabs. Returns (records, failed_urls)."""
    queue: asyncio.Queue[str] = asyncio.Queue()
    for url in urls:
        queue.put_nowait(url)

    records: list[dict] = []
    failed: list[str] = []
    scraped_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    total = len(urls)

    async def worker() -> None:
        page = await context.new_page()
        try:
            while True:
                try:
                    url = queue.get_nowait()
                except asyncio.QueueEmpty:
                    return
                try:
                    html = await fetch_html(page, url, settings)
                    record = parse_product(html, url)
                    record["scraped_at"] = scraped_at
                    records.append(record)
                except FetchError as exc:
                    log.error("%s", exc)
                    failed.append(url)
                done = len(records) + len(failed)
                if done % 25 == 0 or done == total:
                    log.info("Products: %d/%d done", done, total)
                await _polite_pause(settings)
        finally:
            await page.close()

    await asyncio.gather(*(worker() for _ in range(max(1, settings.concurrency))))
    return records, failed


async def crawl(settings: Settings) -> tuple[list[dict], list[str]]:
    """Full run: catalog pages first, then every product page."""
    async with async_playwright() as pw:
        browser: Browser = await pw.chromium.launch(headless=settings.headless)
        context = await browser.new_context(user_agent=USER_AGENT)
        await context.route("**/*", _block_heavy)
        try:
            listing_page = await context.new_page()
            urls = await collect_product_urls(listing_page, settings)
            await listing_page.close()
            log.info("Found %d product pages, opening them with %d tabs", len(urls), settings.concurrency)
            return await scrape_products(context, urls, settings)
        finally:
            await context.close()
            await browser.close()
