"""Reserve Bank of Australia: the statistical tables as CSV (www.rba.gov.au/statistics/tables/csv).

Terms read 18 Dec 2026 (www.rba.gov.au/copyright): material is under Creative Commons Attribution
4.0 International with attribution to the RBA. Financial data may be used commercially if nothing
states or implies that the RBA endorses the use; content the RBA took from a third party (the ABS)
stays under that party's terms. One request returns a whole table, so a table is read once and
every series of the run is taken from it.

A table has a block of header rows (Title, Units, Series ID ...) and then one dated row per
period: daily tables use "09-Dec-2026", monthly ones "31/10/2026" or "30-Nov-2026".
"""

import csv
import io
from datetime import date, datetime
from typing import Any

import xlrd

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://www.rba.gov.au"


class RbaCsvError(SourceError):
    pass


def parse_date(text: str) -> date | None:
    for form in ("%d-%b-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text.strip(), form).date()
        except ValueError:
            continue
    return None


def parse_table(text: str, wanted: set[str]) -> dict[str, list[tuple[date, float]]]:
    """The dated values of the wanted series ids in one table, oldest first."""
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    header = next((r for r in rows if r and r[0] == "Series ID"), None)
    if header is None:
        raise RbaCsvError("rba table has no Series ID row")
    columns = {sid: i for i, sid in enumerate(header) if sid in wanted and i}
    missing = wanted - set(columns)
    if missing:
        raise RbaCsvError(f"rba table has no series {sorted(missing)}")
    out: dict[str, dict[date, float]] = {sid: {} for sid in columns}
    for row in rows:
        when = parse_date(row[0]) if row else None
        if when is None:
            continue
        for sid, i in columns.items():
            cell = row[i].strip() if i < len(row) else ""
            if cell:
                try:
                    out[sid][when] = float(cell)
                except ValueError:
                    raise RbaCsvError(f"rba {sid} value {cell!r} is not a number") from None
    for sid, values in out.items():
        if not values:
            raise RbaCsvError(f"rba returned no values for {sid}")
    return {sid: sorted(v.items()) for sid, v in out.items()}


def parse_history(content: bytes, wanted: set[str]) -> dict[str, list[tuple[date, float]]]:
    """The wanted series of a retired RBA `.xls` history file (Excel serial dates), oldest first.

    The file keeps the table's own series ids (in a "Series ID" or "Mnemonic" row), so the old
    years continue the same series (checked on 18 Dec 2026 for F1 and F2).
    """
    try:
        sheet = xlrd.open_workbook(file_contents=content).sheet_by_index(0)
    except xlrd.XLRDError:
        raise RbaCsvError("rba history file is not a readable workbook") from None
    head = next(
        (r for r in range(sheet.nrows) if str(sheet.cell_value(r, 0)) in ("Series ID", "Mnemonic")),
        None,
    )
    if head is None:
        raise RbaCsvError("rba history file has no Series ID row")
    ids = [str(v) for v in sheet.row_values(head)]
    columns = {sid: i for i, sid in enumerate(ids) if sid in wanted and i}
    missing = wanted - set(columns)
    if missing:
        raise RbaCsvError(f"rba history file has no series {sorted(missing)}")
    out: dict[str, dict[date, float]] = {sid: {} for sid in columns}
    for r in range(head + 1, sheet.nrows):
        serial = sheet.cell_value(r, 0)
        if not isinstance(serial, float):
            continue
        when = xlrd.xldate_as_datetime(serial, sheet.book.datemode).date()
        for sid, i in columns.items():
            cell = sheet.cell_value(r, i)
            if isinstance(cell, float):
                out[sid][when] = cell
    return {sid: sorted(v.items()) for sid, v in out.items() if v}


class RbaCsvClient(HttpSource):
    source = "rba"
    min_interval = 2.0
    error = RbaCsvError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 120.0)
        super().__init__(base_url, **kwargs)

    def history(self, name: str, wanted: set[str]) -> dict[str, list[tuple[date, float]]]:
        res = self.get(f"/statistics/tables/xls-hist/{name}.xls", {}, f"history-{name}")
        return parse_history(res.content, wanted)

    def table(self, name: str, wanted: set[str]) -> dict[str, list[tuple[date, float]]]:
        res = self.get(f"/statistics/tables/csv/{name}.csv", {}, f"table-{name}")
        return parse_table(res.content.decode("latin-1"), wanted)
