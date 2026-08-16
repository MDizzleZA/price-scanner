"""Export current results to .xlsx or .csv."""
from __future__ import annotations

import csv
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from core.models import ProductResult

COLUMNS = ['Store', 'Product', 'Price (R)', 'Availability', 'Details / Deal', 'Status', 'URL']


def _row(r: ProductResult) -> list:
    return [
        r.store,
        r.title,
        r.price if r.price is not None else r.price_text,
        r.availability,
        r.details or r.note,
        r.status,
        r.url,
    ]


def export_csv(path: str, query: str, results: list[ProductResult]) -> None:
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow([f'Price scan: {query}', datetime.now().strftime('%Y-%m-%d %H:%M')])
        writer.writerow(COLUMNS)
        for r in results:
            writer.writerow(_row(r))


def export_xlsx(path: str, query: str, results: list[ProductResult]) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = 'Price scan'
    ws.append([f'Price scan: {query}', datetime.now().strftime('%Y-%m-%d %H:%M')])
    ws['A1'].font = Font(bold=True, size=12)
    ws.append(COLUMNS)
    for cell in ws[2]:
        cell.font = Font(bold=True)
    for r in results:
        ws.append(_row(r))
        if r.url:
            link_cell = ws.cell(row=ws.max_row, column=len(COLUMNS))
            link_cell.hyperlink = r.url
            link_cell.font = Font(color='0563C1', underline='single')
    widths = [22, 60, 14, 16, 30, 12, 60]
    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width
    for row in ws.iter_rows(min_row=3, min_col=3, max_col=3):
        for cell in row:
            if isinstance(cell.value, (int, float)):
                cell.number_format = '#,##0.00'
    wb.save(path)
