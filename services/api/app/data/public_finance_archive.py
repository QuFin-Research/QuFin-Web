"""Quarters of Norway's government debt that Eurostat's table does not hold.

Statistics Norway, table 11559 (gross public debt at face value, general government, total, million
kroner), read on 26 Dec 2026; licence CC BY 4.0 (https://www.ssb.no/en/diverse/lisens, read the same
day). Eurostat starts in 2000 Q1. In the 106 shared quarters the two are equal to the end
of 2011 and never more than 0.22% apart after, so the older quarters are
joined without a break (rules 33 and 40).
"""

from datetime import date

_NORWAY_DEBT = """
300281 235464 235260 241465 288874 294449 270286 283572 282921
283721 278076 275600 274563 260245 279120 301033 313194
"""
OLDER_QUARTERS: dict[str, tuple[tuple[date, float], ...]] = {
    "ESTAT_GOVDEBT_NO": tuple(
        (date(1995 + (3 + i) // 4, (3 + i) % 4 * 3 + 1, 1), float(value))
        for i, value in enumerate(_NORWAY_DEBT.split())
    )
}
