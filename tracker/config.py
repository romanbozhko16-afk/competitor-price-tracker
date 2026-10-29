"""Run settings. Everything a client might want to change lives here or on the command line."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_START_URL = "https://books.toscrape.com/"


@dataclass
class Settings:
    # Where the crawl starts. Any catalog or category page of the target site works.
    start_url: str = DEFAULT_START_URL
    # Safety limits so a run never goes out of control.
    max_pages: int = 50  # catalog pages to walk
    max_products: int = 1000  # product pages to open
    # How many browser tabs work in parallel. Kept low to be polite to the site.
    concurrency: int = 4
    # Random pause (seconds) between requests from the same tab.
    delay_min: float = 0.3
    delay_max: float = 0.8
    # Retries for timeouts and server errors, with exponential backoff.
    retries: int = 3
    timeout_ms: int = 30_000
    headless: bool = True
    # Output locations.
    data_dir: Path = field(default_factory=lambda: Path("data"))
    reports_dir: Path = field(default_factory=lambda: Path("reports"))
