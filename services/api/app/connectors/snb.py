"""Swiss National Bank (SNB) data portal, keyless.

Read 23 Dec 2026: `https://data.snb.ch/api/cube/<cube>/data/csv/en` returns a whole cube as
semicolon-separated text: a few header lines, then `"Date";"D0";["D1";]"Value"`. Each series is one
row set picked by its dimension codes (the cube's `/dimensions/en` lists them). An empty value
means not available and is skipped, never read as zero. Terms (snb.ch copyright page, read
22 Dec 2026): non-commercial use only, QuFin's declared use (docs/licence-register.md); the
series are tagged "License" for the day that changes.
"""

import csv
import io
from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://data.snb.ch"


class SnbError(SourceError):
    pass


def parse_period(label: str) -> date:
    """`2026` a year, `2026-11` a month, `2026-Q3` a quarter; dated by the first day."""
    try:
        year, _, rest = label.partition("-")
        if not rest:
            return date(int(year), 1, 1)
        if rest.startswith("Q"):
            return date(int(year), (int(rest[1:]) - 1) * 3 + 1, 1)
        return date(int(year), int(rest), 1)
    except ValueError:
        raise SnbError(f"snb period {label!r} is not a year, month or quarter") from None


def parse_csv(content: bytes, codes: tuple[str, ...]) -> list[tuple[date, float]]:
    """The dated values of the rows whose dimension codes equal `codes`, oldest first."""
    text = content.decode("utf-8-sig", errors="replace")
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.startswith('"Date"')), None)
    if start is None:
        raise SnbError("snb response has no data header")
    out: dict[date, float] = {}
    for row in csv.reader(io.StringIO("\n".join(lines[start + 1 :])), delimiter=";"):
        if len(row) != len(codes) + 2 or tuple(row[1:-1]) != codes:
            continue
        raw = row[-1].strip()
        if not raw:
            continue
        try:
            out[parse_period(row[0])] = float(raw)
        except ValueError:
            raise SnbError(f"snb value {raw!r} is not a number") from None
    if not out:
        raise SnbError(f"snb returned no values for {codes}")
    return sorted(out.items())


class SnbClient(HttpSource):
    source = "snb"
    min_interval = 1.0
    error = SnbError

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 90.0)
        super().__init__(base_url, **kwargs)

    def series(self, cube: str, codes: tuple[str, ...], start: date) -> list[tuple[date, float]]:
        res = self.get(f"/api/cube/{cube}/data/csv/en", {}, f"{cube}-{'-'.join(codes)}")
        return [(d, v) for d, v in parse_csv(res.content, codes) if d >= start]
