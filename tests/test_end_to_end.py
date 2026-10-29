"""Full runs with a real headless browser against the local mock shop."""

from __future__ import annotations

from openpyxl import load_workbook

from tracker.cli import run
from tracker.config import Settings
from tracker.storage import list_snapshots


def _settings(url, tmp_path):
    return Settings(
        start_url=url,
        concurrency=3,
        delay_min=0,
        delay_max=0,
        retries=2,
        timeout_ms=10_000,
        data_dir=tmp_path / "data",
        reports_dir=tmp_path / "reports",
    )


def test_two_runs_detect_changes(site_v1, site_v2, tmp_path):
    # Week 1: baseline
    assert run(_settings(site_v1.url, tmp_path)) == 0
    assert len(list_snapshots(tmp_path / "data")) == 1

    # Week 2: the shop changed some prices and stock
    assert run(_settings(site_v2.url, tmp_path)) == 0
    assert len(list_snapshots(tmp_path / "data")) == 2

    reports = sorted((tmp_path / "reports").glob("*.xlsx"))
    wb = load_workbook(reports[-1])
    assert wb.sheetnames[:7] == [
        "Summary", "Price changes", "New products", "Removed products",
        "Stock changes", "By category", "All products",
    ]

    summary = {row[0]: row[1] for row in wb["Summary"].iter_rows(min_row=2, values_only=True) if row[0]}
    assert summary["Products tracked"] == 23
    assert summary["Price went up"] == 1
    assert summary["Price went down"] == 1
    assert summary["New products"] == 1
    assert summary["Removed products"] == 1
    assert summary["Went out of stock"] == 1
    assert summary["Back in stock"] == 1

    changes = list(wb["Price changes"].iter_rows(min_row=2, values_only=True))
    assert {(r[0], r[1]) for r in changes} == {("Up", "Book Number 1"), ("Down", "Book Number 2")}


def test_max_products_limit(site_v1, tmp_path):
    s = _settings(site_v1.url, tmp_path)
    s.max_products = 5
    assert run(s) == 0
    wb = load_workbook(sorted((tmp_path / "reports").glob("*.xlsx"))[-1])
    assert wb["All products"].max_row == 6  # header + 5


def test_missing_product_page_is_reported_not_fatal(site_v1, tmp_path):
    # Delete one product page: the run must finish and list it under "Failed pages".
    (site_v1.root / "catalogue" / "book-number-4_1004" / "index.html").unlink()
    assert run(_settings(site_v1.url, tmp_path)) == 0
    wb = load_workbook(sorted((tmp_path / "reports").glob("*.xlsx"))[-1])
    assert "Failed pages" in wb.sheetnames
    failed = [r[0] for r in wb["Failed pages"].iter_rows(min_row=2, values_only=True)]
    assert len(failed) == 1 and "book-number-4_1004" in failed[0]
