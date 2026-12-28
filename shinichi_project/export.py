"""Shinichi Export Module

Writes scan results to TXT, CSV and XLSX files.
"""

from __future__ import annotations

import csv
import os
import re

from shinichi_project.result import QueryResult, QueryStatus

COLUMNS = [
    "username",
    "name",
    "url_main",
    "url_user",
    "exists",
    "http_status",
    "response_time_s",
]

# Spreadsheet apps treat a cell that starts with one of these as a formula.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

# Not allowed in file names on Windows; "/" is a folder separator everywhere.
_UNSAFE_IN_FILE_NAME = re.compile(r'[\x00-\x1f/\\:*?"<>|]')

Results = dict[str, dict[str, "str | QueryResult"]]


def _safe_file_name(text: str) -> str:
    """Percent-encode the characters that file names cannot hold."""
    return _UNSAFE_IN_FILE_NAME.sub(lambda match: f"%{ord(match[0]):02X}", text)


def output_path(username: str, extension: str, folder: str | None = None, prefix: str = "") -> str:
    """Return the path for ``<prefix><username>.<extension>``, inside ``folder`` if given.

    Characters that file names cannot hold are percent-encoded.
    """
    file_name = f"{_safe_file_name(prefix)}{_safe_file_name(username)}.{extension}"
    if folder:
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, file_name)
    return file_name


def _rows(username: str, results: Results, include_all: bool) -> list[list]:
    """Build one row per site: every site if ``include_all``, else only hits."""
    rows = []
    for site, data in results.items():
        status: QueryResult = data["status"]
        if not include_all and status.status != QueryStatus.CLAIMED:
            continue
        rows.append(
            [
                username,
                site,
                data["url_main"],
                data["url_user"],
                str(status.status),
                data["http_status"],
                "" if status.query_time is None else status.query_time,
            ]
        )
    return rows


def _csv_safe(value):
    """Stop a spreadsheet from running a cell value as a formula."""
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def write_txt(path: str, results: Results) -> None:
    """Write found profile links and a total."""
    found = [
        data["url_user"]
        for data in results.values()
        if data["status"].status == QueryStatus.CLAIMED
    ]
    with open(path, "w", encoding="utf-8") as file:
        for url in found:
            file.write(url + "\n")
        file.write(f"Total Websites Username Detected On : {len(found)}\n")


def write_csv(path: str, username: str, results: Results, include_all: bool) -> None:
    """Write one row per site, hits only unless ``include_all``."""
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        for row in _rows(username, results, include_all):
            writer.writerow([_csv_safe(value) for value in row])


def write_xlsx(path: str, username: str, results: Results, include_all: bool) -> None:
    """Write the same columns as CSV to a spreadsheet, with clickable URLs."""
    from openpyxl import Workbook  # Imported here: only needed for --xlsx.
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

    url_columns = {COLUMNS.index("url_main"), COLUMNS.index("url_user")}

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "results"
    sheet.append(COLUMNS)
    for row_index, row in enumerate(_rows(username, results, include_all), start=2):
        for col_index, value in enumerate(row):
            if isinstance(value, str):
                # Control characters make a spreadsheet that Excel cannot open.
                value = ILLEGAL_CHARACTERS_RE.sub("", value)
            cell = sheet.cell(row=row_index, column=col_index + 1, value=value)
            if isinstance(value, str):
                # Store text as text, never as a formula.
                cell.data_type = "s"
                if col_index in url_columns and value.startswith(("http://", "https://")):
                    cell.hyperlink = value
                    cell.style = "Hyperlink"
    workbook.save(path)
