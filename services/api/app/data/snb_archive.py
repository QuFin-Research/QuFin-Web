"""Months the Swiss National Bank keeps only in its historical workbook.

From "Historical time series: interest rates" (sheet 2.1_M, column "3 months, yields on money
market debt register claims of the Confederation", percent, monthly average) at
https://www.snb.ch/dam/jcr:7d42dd04-945c-4e40-8e40-1fd20d372e3f/histz_rd.n.xls, read on
25 Dec 2026. The workbook runs from January 1980 to October 2007 and equals the data portal in all
184 shared months, so the join is not a break (rules 16, 33 and 40).
"""

from datetime import date

_BILL_3M = """
8.75 8.998 8.449 8.814 8.163 8.162 8.449 8.424 8.034 7.377 7.998 8.201
8.123 7.396 7.699 7.806 7.621 7.498 7.6 7.625 7.753 8.111 7.802 7.901
"""

OLDER_MONTHS: dict[str, list[tuple[date, float]]] = {
    "SNB_BILL_3M": [
        (date(1990 + i // 12, i % 12 + 1, 1), float(v)) for i, v in enumerate(_BILL_3M.split())
    ]
}


def older_months(series_id: str, start: date, before: date) -> list[tuple[date, float]]:
    return [(p, v) for p, v in OLDER_MONTHS.get(series_id, []) if start <= p < before]
