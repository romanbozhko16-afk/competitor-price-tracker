"""Write the Excel report a client opens on Monday morning."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .diff import Changes

HEADER_FILL = PatternFill("solid", fgColor="1F2937")
HEADER_FONT = Font(bold=True, color="FFFFFF")
UP_FONT = Font(color="B91C1C", bold=True)  # red: competitor got more expensive
DOWN_FONT = Font(color="047857", bold=True)  # green: competitor got cheaper
MONEY_FORMAT = '#,##0.00'

PRETTY = {
    "title": "Product",
    "category": "Category",
    "price": "Price",
    "price_old": "Old price",
    "price_new": "New price",
    "change": "Change",
    "change_pct": "Change %",
    "currency": "Currency",
    "in_stock": "In stock",
    "stock_count": "Stock qty",
    "rating": "Rating",
    "reviews": "Reviews",
    "upc": "UPC",
    "url": "Link",
    "scraped_at": "Scraped at (UTC)",
    "direction": "Direction",
}


def _style_sheet(ws: Worksheet, df: pd.DataFrame) -> None:
    ws.freeze_panes = "A2"
    # Print-friendly: landscape, all columns on one page width.
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(vertical="center")
    if not df.empty:
        ws.auto_filter.ref = ws.dimensions

    headers = [c.value for c in ws[1]]
    for idx, header in enumerate(headers, start=1):
        letter = get_column_letter(idx)
        values = [str(header)] + [str(v) for v in df.iloc[:, idx - 1].tolist()] if not df.empty else [str(header)]
        width = min(max(len(v) for v in values) + 2, 60)
        ws.column_dimensions[letter].width = max(width, 10)

        if header in {"Price", "Old price", "New price", "Change", "Avg price", "Min price", "Max price"}:
            for row in ws.iter_rows(min_row=2, min_col=idx, max_col=idx):
                row[0].number_format = MONEY_FORMAT
        if header == "Link":
            ws.column_dimensions[letter].width = 12
            for row in ws.iter_rows(min_row=2, min_col=idx, max_col=idx):
                cell = row[0]
                if cell.value:
                    cell.hyperlink = str(cell.value)
                    cell.value = "Open"
                    cell.font = Font(color="2563EB", underline="single")
        if header in {"Change", "Change %"}:
            for row in ws.iter_rows(min_row=2, min_col=idx, max_col=idx):
                cell = row[0]
                if isinstance(cell.value, (int, float)):
                    cell.font = UP_FONT if cell.value > 0 else DOWN_FONT
                    cell.number_format = '+0.0"%";-0.0"%"' if header == "Change %" else '+#,##0.00;-#,##0.00'


def _pretty_run_label(stem: str) -> str:
    """'2026-10-22_130839' -> 'Run of 2026-10-22 13:08'."""
    try:
        return "Run of " + datetime.strptime(stem[:17], "%Y-%m-%d_%H%M%S").strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return stem


def _write(writer: pd.ExcelWriter, name: str, df: pd.DataFrame, empty_note: str) -> None:
    if df is None or df.empty:
        pd.DataFrame({"Note": [empty_note]}).to_excel(writer, sheet_name=name, index=False)
        _style_sheet(writer.sheets[name], pd.DataFrame({"Note": [empty_note]}))
        return
    out = df.rename(columns=PRETTY)
    out.to_excel(writer, sheet_name=name, index=False)
    _style_sheet(writer.sheets[name], out)


def write_report(
    current: pd.DataFrame,
    changes: Changes,
    out_dir: Path,
    *,
    source: str,
    failed_urls: list[str],
    previous_label: str | None,
    when: datetime | None = None,
) -> Path:
    when = when or datetime.now()
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"price_report_{when:%Y-%m-%d_%H%M%S}.xlsx"

    price_changes = pd.concat(
        [
            changes.price_up.assign(direction="Up") if not changes.price_up.empty else None,
            changes.price_down.assign(direction="Down") if not changes.price_down.empty else None,
        ]
    ) if (not changes.price_up.empty or not changes.price_down.empty) else pd.DataFrame()
    if not price_changes.empty:
        price_changes = price_changes[["direction", "title", "category", "price_old", "price_new", "change", "change_pct", "url"]]

    stock_changes = pd.concat(
        [
            changes.out_of_stock.assign(direction="Went out of stock"),
            changes.back_in_stock.assign(direction="Back in stock"),
        ]
    )
    if not stock_changes.empty:
        stock_changes = stock_changes[["direction", "title", "category", "price", "url"]]

    summary_rows = [
        ("Report generated", when.strftime("%Y-%m-%d %H:%M")),
        ("Source", source),
        ("Compared with", _pretty_run_label(previous_label) if previous_label else "First run, nothing to compare yet"),
        ("Products tracked", len(current)),
        ("Pages that failed", len(failed_urls)),
        ("", ""),
    ]
    summary_rows += [(label, count) for label, count in changes.counts().items()]
    if not current.empty and current["price"].notna().any():
        summary_rows += [
            ("", ""),
            ("Average price", round(float(current["price"].mean()), 2)),
            ("Cheapest", f'{current.loc[current["price"].idxmin(), "title"]} ({current["price"].min():.2f})'),
            ("Most expensive", f'{current.loc[current["price"].idxmax(), "title"]} ({current["price"].max():.2f})'),
        ]
    summary = pd.DataFrame(summary_rows, columns=["Metric", "Value"])

    by_category = pd.DataFrame()
    if not current.empty:
        by_category = (
            current.groupby("category", dropna=False)
            .agg(products=("upc", "count"), avg_price=("price", "mean"), min_price=("price", "min"), max_price=("price", "max"))
            .round(2)
            .sort_values("products", ascending=False)
            .reset_index()
            .rename(columns={"category": "Category", "products": "Products", "avg_price": "Avg price", "min_price": "Min price", "max_price": "Max price"})
        )

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Summary", index=False)
        ws = writer.sheets["Summary"]
        _style_sheet(ws, summary)
        ws.column_dimensions["A"].width = 22
        ws.column_dimensions["B"].width = 48
        change_labels = set(changes.counts())
        for label_cell, value_cell in ws.iter_rows(min_row=2, max_col=2):
            value_cell.alignment = Alignment(horizontal="left")
            if label_cell.value in change_labels:
                label_cell.font = Font(bold=True)
                if value_cell.value:
                    value_cell.font = Font(bold=True)

        _write(writer, "Price changes", price_changes, "No price changes since the last run.")
        _write(writer, "New products", changes.new if previous_label else pd.DataFrame(), "No new products since the last run.")
        _write(writer, "Removed products", changes.removed, "No products disappeared since the last run.")
        _write(writer, "Stock changes", stock_changes, "No stock changes since the last run.")
        _write(writer, "By category", by_category, "No data.")
        _write(writer, "All products", current, "No products were scraped.")

        if failed_urls:
            pd.DataFrame({"Failed URL": failed_urls}).to_excel(writer, sheet_name="Failed pages", index=False)
            _style_sheet(writer.sheets["Failed pages"], pd.DataFrame({"Failed URL": failed_urls}))

    return path
