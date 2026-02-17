"""
Utility functions for the CRM application
"""

import csv
from io import BytesIO, StringIO
from typing import List, Dict, Any

from django.http import HttpResponse

# Optional dependency for Excel export
try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


def export_to_csv(filename: str, headers: List[str], data: List[List[Any]]) -> HttpResponse:
    """
    Export data to CSV format with Arabic support (UTF-8 BOM for Excel compatibility).

    Args:
        filename: Name of the file to download (without extension)
        headers: List of column headers
        data: List of rows, where each row is a list of values

    Returns:
        HttpResponse with CSV file
    """
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = f'attachment; filename="{filename}.csv"'

    # Use UTF-8 BOM for Excel compatibility with Arabic
    response.write('\ufeff')

    writer = csv.writer(response)
    writer.writerow(headers)
    writer.writerows(data)

    return response


def export_to_excel(filename: str, headers: List[str], data: List[List[Any]], sheet_name: str = "البيانات") -> HttpResponse:
    """
    Export data to Excel (XLSX) format with Arabic support and styling.

    Args:
        filename: Name of the file to download (without extension)
        headers: List of column headers
        data: List of rows, where each row is a list of values
        sheet_name: Name of the Excel sheet (default: "البيانات")

    Returns:
        HttpResponse with Excel file

    Raises:
        ImportError: If openpyxl is not installed
    """
    if not HAS_OPENPYXL:
        raise ImportError("openpyxl is required for Excel export. Install it with: pip install openpyxl")

    # Create workbook and sheet
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name

    # Set RTL mode for Arabic
    ws.sheet_view.rightToLeft = True

    # Header styling
    header_font = Font(bold=True, color="FFFFFF", size=12)
    header_fill = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")

    # Write headers with styling
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment

    # Write data rows
    for row_idx, row_data in enumerate(data, start=2):
        for col_idx, value in enumerate(row_data, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.alignment = Alignment(horizontal="right")  # RTL alignment

    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)  # Max width 50
        ws.column_dimensions[column_letter].width = adjusted_width

    # Save to BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    # Create response
    response = HttpResponse(
        content=output.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}.xlsx"'

    return response
