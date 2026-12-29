"""Zeros that stand for "no figure", and zeros that were checked and kept.

A publisher sometimes writes 0 where it has no value. Stored as data it reads as a fall to
nothing. Each range in `PLACEHOLDER_ZEROS` was compared at the publisher on 25 Dec 2026 and cannot
be a real value; zeros in it are dropped at every load (rules 12 and 40). `ZEROS_KEPT` lists the
series that open with zeros, or are mostly zeros, and are kept as published, with the reason.
"""

from collections.abc import Iterable
from datetime import date

# series id: (first period, last period, why the zeros cannot be values)
PLACEHOLDER_ZEROS: dict[str, tuple[date, date, str]] = {
    **{
        series_id: (
            date(1993, 1, 1),
            date(2001, 12, 1),
            "Census's history workbook shows 0 in all 108 months, in a format that hides it, while "
            "total construction in the same rows is not zero.",
        )
        for series_id in ("CENSUS_VIP_T_A00XX", "CENSUS_VIP_T_ANRXX")
    },
    "WB_TRD_VEN": (
        date(1991, 1, 1),
        date(2011, 1, 1),
        "The World Bank shows Venezuela's exports and imports both as 0 for 1991 to 2011, between "
        "18.6 billion dollars of exports in 1990 and 110.1 billion in 2012.",
    ),
    **{
        f"ESTAT_BOP_IIP{side}_LT": (
            date(1995, 1, 1),
            date(1996, 10, 1),
            "Eurostat shows Lithuania's assets, liabilities and net position all as 0 for 1995 and "
            "1996, then 1,993 million euro of assets in the first quarter of 1997.",
        )
        for side in "ALN"
    },
}

_CAPITAL = (
    "The capital account is published as 0 with no flag. It is small and may not have been "
    "recorded separately then; the publisher does not say, so the zeros are kept as published."
)
ZEROS_KEPT: dict[str, str] = {
    **dict.fromkeys(
        (
            "ESTAT_BOPM_KABAL_RS",
            "ESTAT_BOP_KABAL_ME",
            "IMF_BOP_KABAL_MEX",
            "IMF_BOP_KABAL_MYS",
            "OECD_BOP_KABAL_IDN",
            "OECD_BOP_KABAL_IND",
            "OECD_BOP_KABAL_KOR",
            "OECD_BOP_KABAL_NZL",
            "OECD_BOP_KABAL_SAU",
        ),
        _CAPITAL,
    ),
    **dict.fromkeys(
        ("BIS_DSSFIN_SK", "BIS_DSSNFC_TR"),
        "Bonds outstanding, in a market that was only starting: 0 means none recorded.",
    ),
    "WTO_TARIFF_HKG": (
        "Hong Kong charges no customs duty: the WTO's tariff profile gives an average of 0.0 and "
        "100% of tariff lines duty-free in 2025."
    ),
    "WTO_TARIFF_SGP": (
        "Singapore charges duty on six tariff lines only (beer and samsu), so its average rounds "
        "to 0.0 in most years."
    ),
}


def is_placeholder(series_id: str, period: date, value: float | None) -> bool:
    found = PLACEHOLDER_ZEROS.get(series_id)
    return found is not None and value == 0 and found[0] <= period <= found[1]


def without_placeholders(
    series_id: str, observations: Iterable[tuple[date, float | None]]
) -> list[tuple[date, float | None]]:
    return [(p, v) for p, v in observations if not is_placeholder(series_id, p, v)]
