"""Government balance and debt from the IMF's World Economic Outlook, for economies without a
national or Eurostat series in QuFin (rules 16 and 38). Read 26 and 27 Dec 2026, edition of 13 Oct
2026.

The outlook holds forecasts too. The IMF names the last actual year of each series, and nothing
after it is stored. The notes of the UAE and Qatar name an older period, but they are the same words
in the three editions compared while the yearly mark moved on, so the mark decides. Left out:
Venezuela (its last actual year is 2017) and Serbia's balance as a share of GDP (no last actual year
is named).
"""

from dataclasses import dataclass
from datetime import date

from app.data.imf_outlook_archive import OLDER_YEARS

OUTLOOK_FLOW = "IMF.RES,WEO"
OUTLOOK_RELEASE = "World Economic Outlook (IMF)"
_BALANCE = "General government net lending (+) or borrowing (-)"
_DEBT = "General government gross debt"
# QuFin's name -> (IMF indicator, title, concept, share of GDP)
MEASURES: dict[str, tuple[str, str, str, bool]] = {
    "GOVBAL": ("GGXCNL", _BALANCE, "budget_balance", False),
    "GOVBALGDP": ("GGXCNL_NGDP", _BALANCE, "budget_balance_to_gdp", True),
    "GOVDEBT": ("GGXWDG", _DEBT, "government_debt_outstanding", False),
    "GOVDEBTGDP": ("GGXWDG_NGDP", _DEBT, "government_debt_to_gdp", True),
}
OUTLOOK_INDICATORS = tuple(m[0] for m in MEASURES.values())
# ISO3 -> (ISO2, currency)
AREAS: dict[str, tuple[str, str]] = {
    "ALB": ("AL", "ALL"),
    "AND": ("AD", "EUR"),
    "ARE": ("AE", "AED"),
    "ARG": ("AR", "ARS"),
    "ARM": ("AM", "AMD"),
    "AUS": ("AU", "AUD"),
    "AZE": ("AZ", "AZN"),
    "BHR": ("BH", "BHD"),
    "BIH": ("BA", "BAM"),
    "BLR": ("BY", "BYN"),
    "BRA": ("BR", "BRL"),
    "BRN": ("BN", "BND"),
    "CAN": ("CA", "CAD"),
    "CHE": ("CH", "CHF"),
    "CHL": ("CL", "CLP"),
    "CHN": ("CN", "CNY"),
    "CMR": ("CM", "XAF"),
    "COG": ("CG", "XAF"),
    "COL": ("CO", "COP"),
    "EGY": ("EG", "EGP"),
    "GBR": ("GB", "GBP"),
    "GHA": ("GH", "GHS"),
    "HKG": ("HK", "HKD"),
    "IDN": ("ID", "IDR"),
    "IND": ("IN", "INR"),
    "IRN": ("IR", "IRR"),
    "ISL": ("IS", "ISK"),
    "ISR": ("IL", "ILS"),
    "JPN": ("JP", "JPY"),
    "KEN": ("KE", "KES"),
    "KHM": ("KH", "KHR"),
    "KOR": ("KR", "KRW"),
    "KWT": ("KW", "KWD"),
    "LIE": ("LI", "CHF"),
    "MDA": ("MD", "MDL"),
    "MEX": ("MX", "MXN"),
    "MKD": ("MK", "MKD"),
    "MNE": ("ME", "EUR"),
    "MYS": ("MY", "MYR"),
    "NGA": ("NG", "NGN"),
    "NZL": ("NZ", "NZD"),
    "OMN": ("OM", "OMR"),
    "QAT": ("QA", "QAR"),
    "RUS": ("RU", "RUB"),
    "SAU": ("SA", "SAR"),
    "SGP": ("SG", "SGD"),
    "SRB": ("RS", "RSD"),
    "TUR": ("TR", "TRY"),
    "UKR": ("UA", "UAH"),
    "USA": ("US", "USD"),
    "UZB": ("UZ", "UZS"),
    "ZAF": ("ZA", "ZAR"),
}
_HELD_ELSEWHERE: dict[str, frozenset[str]] = {
    "GOVBAL": frozenset({"AUS", "CAN", "CHE", "ISL", "SGP", "USA"}),
    "GOVBALGDP": frozenset({"CHE", "ISL", "SRB"}),
    "GOVDEBT": frozenset({"AUS", "CAN", "SGP", "USA"}),
    "GOVDEBTGDP": frozenset({"AUS", "USA"}),
}
# Not loaded: a jump whose cause is not documented (docs/procedures/load-series.md), 27 Dec 2026.
# Balance or debt, ISO3 -> what is wrong.
HELD_BACK: dict[tuple[str, str], str] = {
    ("GOVDEBT", "ISL"): "Rises from 43 to 76% of GDP in 1999; the IMF's historical table falls.",
    ("GOVDEBT", "QAT"): "Rises from 20 to 46% of GDP in 1993, far more than the deficit of 10%.",
    ("GOVDEBT", "AZE"): "Rises from 14 to 25% of GDP in 1999 and is back at 13% a year later.",
    ("GOVBAL", "AZE"): "A surplus of 22% of GDP in 2001; the EBRD reported 1.5% for that year.",
}
OUTLOOK_IDS: dict[str, tuple[str, str]] = {  # QuFin id -> (measure, ISO3)
    f"IMF_{key}_{area}": (key, area)
    for key in MEASURES
    for area in AREAS
    if area not in _HELD_ELSEWHERE[key] and (key.removesuffix("GDP"), area) not in HELD_BACK
}
# A fiscal year such as "FY2024/25" is filed under the year it starts in, except here, where the
# IMF's note says it is filed under the year it ends in.
FILED_BY_END = frozenset({"EGY"})
# Year Y was actual in the October edition of Y+1 for most (editions of October 2025, April 2026 and
# October 2026 compared). For these it comes in April of Y+2, and for Liechtenstein in October.
_LATE_APRIL = frozenset({"BHR", "IND", "IRN", "JPN", "KOR", "KWT", "SGP", "ZAF"})
_LATE_OCTOBER = frozenset({"LIE"})


def last_actual_year(area: str, mark: str) -> int:
    """The year of the IMF's mark: "2025", or "FY2024/25" as the IMF files it for this economy."""
    if not mark.startswith("FY"):
        return int(mark)
    start = int(mark[2:6])
    return start + 1 if area in FILED_BY_END else start


def outlook_release(area: str, period: date) -> date:
    """When a year's actual figure was out, erring late: the end of the edition's month."""
    if area in _LATE_APRIL:
        return _last_weekday(period.year + 2, 4, 30)
    return _last_weekday(period.year + (2 if area in _LATE_OCTOBER else 1), 10, 31)


def _last_weekday(year: int, month: int, day: int) -> date:
    found = date(year, month, day)
    return found.replace(day=day - max(0, found.weekday() - 4))


# --- Why each series starts when it does, and what it covers ------------------------------------
_READ = "checked 27 Dec 2026"
_BALANCE_FROM: dict[int, tuple[str, ...]] = {
    1991: ("ARE", "SAU"),
    1992: ("UZB",),
    1993: ("ARG", "IDN"),
    1994: ("AZE",),
    1995: ("MDA", "UKR"),
    1996: ("KHM",),
    1997: ("ALB", "MKD"),
    1998: ("BIH", "RUS"),
    1999: ("EGY",),
    2000: ("CMR", "ISR", "SRB", "TUR", "ZAF"),
    2001: ("AND", "BLR", "BRA", "USA"),
    2002: ("MNE",),
    2005: ("ARM",),
    2011: ("LIE",),
    2012: ("KOR",),
}
_DEBT_FROM: dict[int, tuple[str, ...]] = {
    1991: ("CHL", "IND", "KWT", "SAU"),
    1992: ("ARG",),
    1995: ("AZE", "CHN", "MDA"),
    1996: ("ARM", "COL", "IRN", "KHM", "MEX"),
    1997: ("ALB", "RUS", "UKR", "UZB"),
    1998: ("BIH", "CMR", "EGY", "KEN"),
    1999: ("ARE", "MKD"),
    2000: ("BRA", "COG", "IDN", "ISR", "SRB", "TUR", "ZAF"),
    2001: ("AND",),
    2002: ("MNE",),
    2004: ("BLR", "HKG"),
    2006: ("BRN",),
    2011: ("LIE",),
    2012: ("KOR",),
}
BALANCE_START = {a: y for y, areas in _BALANCE_FROM.items() for a in areas}
DEBT_START = {a: y for y, areas in _DEBT_FROM.items() for a in areas}
# First year from 1990 of figures not joined. The IMF's historical debt table equals the outlook in
# later years because it copies it; its older part could not be confirmed to count the same things
# (China jumps from 6 to 21% of GDP at the join). The World Bank's cover central government only.
OLDER_HISTORY = {
    "ALB": 1994,
    "ARE": 1990,
    "ARG": 1990,
    "ARM": 1993,
    "AZE": 1993,
    "BLR": 1994,
    "BRA": 1990,
    "BRN": 2001,
    "CHL": 1990,
    "CHN": 1990,
    "CMR": 1990,
    "COG": 1990,
    "COL": 1990,
    "EGY": 1990,
    "HKG": 2001,
    "IDN": 1990,
    "IND": 1990,
    "IRN": 1990,
    "ISR": 1990,
    "KEN": 1990,
    "KOR": 1990,
    "MEX": 1990,
    "MKD": 1995,
    "RUS": 1992,
    "TUR": 1990,
    "UKR": 1992,
    "ZAF": 1990,
}
OLDER_BANK_BALANCE = {
    "ALB": 1995,
    "ARG": 1990,
    "ARM": 2004,
    "BLR": 1992,
    "CMR": 1990,
    "EGY": 1990,
    "IDN": 1990,
    "ISR": 1990,
    "KOR": 1990,
    "RUS": 1994,
    "TUR": 1990,
    "USA": 1990,
    "ZAF": 1990,
}
OLDER_BANK_DEBT = {
    "ALB": 1995,
    "BLR": 1992,
    "CMR": 1990,
    "IDN": 1990,
    "IND": 1990,
    "ISR": 1990,
    "KOR": 1990,
    "MEX": 1990,
    "TUR": 1990,
    "ZAF": 1990,
}
# The same for the IMF's Global Debt Database, where it differs from the outlook in the years after
# the join or lacks a year (`imf_outlook_archive.py` has the countries that are joined).
OLDER_DATABASE = {
    "ALB": 1994,
    "ARG": 1990,
    "BLR": 1994,
    "BRA": 1990,
    "CHL": 1990,
    "CMR": 1990,
    "COL": 1990,
    "EGY": 1990,
    "HKG": 2001,
    "IDN": 1990,
    "IND": 1990,
    "IRN": 1990,
    "ISR": 1990,
    "KEN": 1990,
    "KHM": 1995,
    "MEX": 1990,
    "MKD": 1994,
    "RUS": 1992,
    "TUR": 1990,
    "UKR": 1995,
    "USA": 1990,
}
_ZEROS = frozenset({"BRN", "COG"})


def _start_note(key: str, area: str) -> str:
    debt = key.startswith("GOVDEBT")
    first = (DEBT_START if debt else BALANCE_START).get(area)
    joined = OLDER_YEARS.get(f"IMF_{key}_{area}")
    if joined:
        first = joined[0][0].year
    if first is None or first <= 1990:
        return ""
    if joined:
        return f"Starts {first}: {_READ}, the IMF's debt tables hold no unbroken figures before it."
    if area == "USA":
        why = "the IMF says that, due to data limits, most of its US series begin then"
    else:
        why = "the IMF's outlook and Fiscal Monitor hold nothing older and give no reason"
    note = f"Starts {first}: {_READ}, {why}."
    if debt and area in OLDER_HISTORY:
        note += (
            f" The IMF's historical debt table has figures from {OLDER_HISTORY[area]}, but it "
            "could not be confirmed that they count the same things, so they are not joined."
        )
    if debt and area in OLDER_DATABASE:
        note += (
            f" Its Global Debt Database goes back to {OLDER_DATABASE[area]} but does not match the "
            "outlook without a gap, so it is not joined."
        )
    if key == "GOVDEBT" and f"IMF_GOVDEBTGDP_{area}" in OLDER_YEARS:
        note += " Its Global Debt Database, joined to the share of GDP, holds no amounts."
    bank = (OLDER_BANK_DEBT if debt else OLDER_BANK_BALANCE).get(area)
    if bank:
        note += f" The World Bank's, from {bank}, cover central government only."
    if debt and area in _ZEROS:
        note += " The zeros the IMF files before that are left out: its own ratio is blank there."
    return note


_COVERAGE: dict[str, tuple[str, ...]] = {
    "central and local government, social security funds and the central bank": ("ALB",),
    "central and local government and social security funds": (
        "AND",
        "BLR",
        "CHN",
        "ISL",
        "ISR",
        "JPN",
        "KOR",
        "MNE",
        "TUR",
        "UKR",
    ),
    "central and state government and social security funds": ("ARE", "ARG", "MKD", "RUS", "ZAF"),
    "central government only": (
        "ARM",
        "AZE",
        "BHR",
        "BRN",
        "CMR",
        "COG",
        "GHA",
        "HKG",
        "IRN",
        "KEN",
        "OMN",
        "QAT",
        "SAU",
        "SGP",
    ),
    "central, state and local government": ("AUS", "MYS", "NGA", "USA"),
    "central, state and local government and social security funds": (
        "BIH",
        "BRA",
        "CAN",
        "CHE",
        "COL",
        "SRB",
        "UZB",
    ),
    "central and local government": ("CHL", "GBR", "IDN", "KHM", "MDA", "NZL"),
    "central and local government, social security funds and public financial companies": ("EGY",),
    "central and state government": ("IND",),
    "central government and social security funds": ("KWT",),
    "state government only": ("LIE",),
    "central government, social security funds, public financial companies and public companies": (
        "MEX",
    ),
}
COVERS = {area: what for what, areas in _COVERAGE.items() for area in areas}
_EXTRA = {
    "COL": "The last year rests on data to September for general government.",
    "EGY": "Fiscal years from July to June, filed under the year they end in.",
    "HKG": "Fiscal years from April to March, filed under the year they start in.",
    "IND": "Fiscal years from April to March, filed under the year they start in; the total is an "
    "estimate by IMF staff.",
    "IRN": "Iranian years from March to March, filed under the year they start in.",
    "ZAF": "Its debt is that of central government only.",
}


def _difference(area: str) -> str:
    what = COVERS.get(area)
    text = f"The IMF counts {what} here." if what else "The IMF does not say what it counts here."
    return f"{text} {_EXTRA[area]}" if area in _EXTRA else text


OUTLOOK_HISTORY = {
    sid: note for sid, (key, area) in OUTLOOK_IDS.items() if (note := _start_note(key, area))
}
OUTLOOK_DIFFERS = {sid: _difference(area) for sid, (_, area) in OUTLOOK_IDS.items()}

_NOTES = "IMF World Economic Outlook, country notes of the October 2026 edition, read on 2026-12-27"
_IRAN = "IMF staff visit to Iran, concluding statement of 3 Oct 2016, search extract of 2026-12-27"
_BOTH = ("GOVBAL", "GOVBALGDP", "GOVDEBT", "GOVDEBTGDP")
_DEBTS = ("GOVDEBT", "GOVDEBTGDP")


@dataclass(frozen=True)
class OutlookBreak:
    keys: tuple[str, ...]
    area: str
    year: int
    kind: str
    source: str
    what: str


OUTLOOK_BREAKS: tuple[OutlookBreak, ...] = (
    OutlookBreak(
        _BOTH, "MEX", 2008, "definition change", _NOTES,
        "The IMF states a statistical break: its Mexican data follow another manual from 2008.",
    ),
    OutlookBreak(
        _DEBTS, "CHN", 2010, "definition change", _NOTES,
        "From 2010 two thirds of new debt of local government financing vehicles is included.",
    ),
    OutlookBreak(
        _DEBTS, "MDA", 2007, "definition change", _NOTES,
        "Debt of local government and public companies is recorded from 2007.",
    ),
    OutlookBreak(
        ("GOVBAL", "GOVBALGDP"), "BRA", 2010, "method change", _NOTES,
        "To 2009 the central bank's borrowing figures are used; from 2010 the Treasury's accounts.",
    ),
    OutlookBreak(
        _BOTH, "UKR", 2014, "definition change", _NOTES,
        "From 2014 the data leave out Crimea and Sevastopol.",
    ),
    OutlookBreak(
        _DEBTS, "IRN", 2015, "definition change", _IRAN,
        "Debt rises from 11 to 46% of GDP in two years as unpaid government bills are counted in.",
    ),
)  # fmt: skip
