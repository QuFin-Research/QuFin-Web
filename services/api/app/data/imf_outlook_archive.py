"""Older years of government debt as a share of GDP, from the IMF's Global Debt Database.

Read on 27 Dec 2026 (`IMF.FAD,GDD`): general government for Korea and the UAE, central
government for the others, where the outlook counts central government too. A country is joined only
when the five years after the join agree with the outlook within 0.2 points of GDP, so there is no
break (rules 33 and 40). Cameroon agrees too, but its 1997 is missing. The database holds no
amounts.
"""

from datetime import date

_YEARS: dict[str, tuple[int, tuple[float, ...]]] = {
    "KOR": (
        1990,
        (
            12.787315,
            11.92572,
            11.645269,
            10.862126,
            9.631038,
            8.484557,
            7.81054,
            9.69391,
            13.81718,
            15.759142,
            16.087068,
            16.625069,
            16.444395,
            19.101829,
            21.602522,
            24.917414,
            27.043411,
            26.345625,
            25.856443,
            28.790524,
            28.274647,
            31.700104,
        ),
    ),
    "ZAF": (
        1990,
        (
            27.970689,
            30.687874,
            33.068283,
            36.716258,
            43.538338,
            43.662958,
            43.198528,
            42.800634,
            42.723531,
            40.725189,
        ),
    ),
    "ARE": (
        1990,
        (
            4.29987,
            4.972945,
            5.312639,
            6.010875,
            5.58341,
            5.061887,
            3.482607,
            2.858915,
            4.18292,
        ),
    ),
    "COG": (
        1990,
        (
            155.447059,
            142.305982,
            129.842222,
            148.479446,
            231.136058,
            226.322421,
            189.820039,
            198.987176,
            230.181822,
            206.320832,
        ),
    ),
    "BRN": (
        2001,
        (
            2.631982,
            1.768891,
            0.887204,
            0.367085,
            0.287138,
        ),
    ),
    "SAU": (1990, (16.093942,)),
}
OLDER_YEARS: dict[str, tuple[tuple[date, float], ...]] = {
    f"IMF_GOVDEBTGDP_{area}": tuple((date(first + i, 1, 1), v) for i, v in enumerate(values))
    for area, (first, values) in _YEARS.items()
}
