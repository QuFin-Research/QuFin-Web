"""Why each country's quarterly public finance series (Eurostat) starts when it does, and what makes
it differ from the US series. Read at Eurostat, in the EU programme's list of tables, at the IMF and
at Statistics Norway on 26 Dec 2026; sources in docs/assumptions-register.md.
"""

from datetime import date

# First quarter of the unadjusted balance and interest.
_ACCOUNTS_FROM: dict[str, tuple[str, ...]] = {
    "1995 Q1": ("BE", "CH", "CY", "ES", "FR", "RO", "SE"),
    "1998 Q1": ("LU",),
    "1999 Q1": (
        *("BG", "CZ", "DK", "EL", "FI", "HR", "HU", "IT", "LT"),
        *("LV", "MT", "NL", "PL", "PT", "SI", "SK"),
    ),
    "2001 Q1": ("AT",),
    "2002 Q1": ("DE", "EA21", "EE", "IE", "IS", "NO"),
}
# The adjusted balance as a share of GDP, where it differs from the unadjusted one.
_ADJUSTED_FROM = {"BE": "1999 Q1", "CY": "1999 Q1", "ES": "1999 Q1", "IE": "2000 Q1"}
_DEBT_FROM: dict[str, tuple[str, ...]] = {
    "1994 Q4": ("SI",),
    "1995 Q1": ("BE", "ES", "HU"),
    "1995 Q4": ("BG", "HR", "NO"),
    "1996 Q1": ("SE",),
    "1998 Q1": ("LU",),
    "2000 Q1": (
        *("AT", "CY", "CZ", "DE", "DK", "EA21", "EE", "EL", "FI", "FR", "IE", "IT"),
        *("LT", "LV", "MT", "NL", "PL", "PT", "RO", "SK"),
    ),
}
_DEBT_RATIO_FROM = {
    **{geo: "1995 Q4" for geo in ("BE", "ES", "HU", "SI")},
    "NO": "2000 Q1",
}
ACCOUNTS_START = {geo: first for first, geos in _ACCOUNTS_FROM.items() for geo in geos}
DEBT_START = {geo: first for first, geos in _DEBT_FROM.items() for geo in geos}

_READ = "(read 26 Dec 2026)"
DENMARK_HOLE = (
    "2024 Q1 to 2025 Q4 are not published: Eurostat says Denmark sent no update to match its "
    f"corrected annual surplus, so it withholds the balance {_READ}."
)
NORWAY_DEBT = (
    "Statistics Norway's own table (11559) starts then; it gives the quarters before 2000, where "
    "Eurostat's table begins, and equals Eurostat's figures from 2000 to 2011"
)
YEAR_ENDS_ONLY = "Before 2000 only the fourth quarter of each year is published."


def accounts_reason(first: str) -> str:
    if first < "1998":
        return "Eurostat's annual accounts of government start in 1995 too"
    if first == "1999 Q1":
        return "the EU programme asks for quarterly sector accounts from 1999 Q1 only"
    if first < "1999":
        return "the EU programme asks for quarterly sector accounts only from 1999 Q1"
    return (
        "the EU programme asks for quarterly sector accounts from 1999 Q1, but Eurostat says the "
        "length varies by country and gives no reason for the later start"
    )


def debt_reason(first: str) -> str:
    asked = "the EU programme asks for quarterly debt from 2000 Q1 only"
    return asked if first == "2000 Q1" else f"{asked}; this country gives more"


def _note(kind: str, geo: str) -> str:
    if kind == "GOVDEBT" and geo == "NO":
        return f"Starts {DEBT_START[geo]}: {NORWAY_DEBT} {_READ}."
    if kind in ("GOVDEBT", "GOVDEBTGDP"):
        first = DEBT_START[geo]
        if kind == "GOVDEBTGDP":
            first = _DEBT_RATIO_FROM.get(geo, first)
        note = f"Starts {first}: {debt_reason(first)} {_READ}."
        if first == "2000 Q1" and geo != "EA21":
            note += " The IMF's debt from 1999 Q1 is measured another way, so it is not joined."
        return f"{note} {YEAR_ENDS_ONLY}" if geo in {"BG", "SI"} else note
    first = ACCOUNTS_START[geo]
    if kind == "GOVBALGDP" and geo in _ADJUSTED_FROM:
        first = _ADJUSTED_FROM[geo]
        note = f"Starts {first}: Eurostat adjusts this country's figures from then only {_READ}."
        return note + (" Unadjusted figures start in 1995." if geo != "IE" else "")
    note = f"Starts {first}: {accounts_reason(first)} {_READ}."
    if geo == "NO":
        note += (
            " Statistics Norway's figures from 1999 are worked out another way and the IMF lacks "
            "1999 to 2001, so neither is joined."
        )
    if geo == "DK" and kind != "GOVINT":
        note += f" {DENMARK_HOLE}"
    return note


HISTORY: dict[str, str] = {
    f"ESTAT_{kind}_{geo}": _note(kind, geo)
    for kinds, geos in (
        (("GOVBAL", "GOVBALGDP", "GOVINT"), ACCOUNTS_START),
        (("GOVDEBT", "GOVDEBTGDP"), DEBT_START),
    )
    for kind in kinds
    for geo in geos
}
# Against the US series of the same indicator (rule 23). The balance as a share of GDP has none.
DIFFERS: dict[str, str] = {
    f"ESTAT_{kind}_{geo}": what
    for kind, what, geos in (
        (
            "GOVBAL",
            "All levels of government, counted when due, by quarter; the US series is the federal "
            "cash balance by month.",
            ACCOUNTS_START,
        ),
        (
            "GOVINT",
            "All levels of government, by quarter; the US series is federal, by month.",
            ACCOUNTS_START,
        ),
        (
            "GOVDEBT",
            "All levels of government, debt between them left out; the US series is federal.",
            DEBT_START,
        ),
        (
            "GOVDEBTGDP",
            "All levels of government, debt between them left out; the US series is federal and "
            "includes debt held by federal funds.",
            DEBT_START,
        ),
    )
    for geo in geos
}

_FLAG = "The publisher marks a break in this quarter and does not describe it in the table."
_METADATA = "Eurostat, metadata of gov_10q_ggnfa, read on 2026-12-26"
_SCAN = "Eurostat gov_10q_ggnfa, every quarterly change scanned on 2026-12-26"
_FLAGGED = "Eurostat, break flag in the table, read on 2026-12-26"
_BALANCES = ("GOVBAL", "GOVBALGDP")
# (series, quarter, kind, source, what)
BREAK_ROWS: tuple[tuple[str, date, str, str, str], ...] = tuple(
    (f"ESTAT_{kind}_{geo}", quarter, what_kind, source, what)
    for kinds, geo, quarter, what_kind, source, what in (
        ((*_BALANCES, "GOVINT"), "BE", date(2009, 1, 1), "definition change", _FLAGGED, _FLAG),
        ((*_BALANCES, "GOVINT"), "IT", date(2010, 1, 1), "definition change", _FLAGGED, _FLAG),
        (
            _BALANCES,
            "PL",
            date(2001, 1, 1),
            "method change",
            _METADATA,
            "Income taxes are recorded by a new method (time-adjusted cash) from 2001.",
        ),
        (
            _BALANCES,
            "HR",
            date(2002, 1, 1),
            "method change",
            _METADATA,
            "From 1995 to 2001 taxes and social contributions are recorded when paid, for lack of "
            "data; from 2002 when due.",
        ),
        (
            _BALANCES,
            "RO",
            date(1995, 4, 1),
            "suspect value",
            _SCAN,
            "A deficit of about 29% of GDP in this quarter and a surplus of about 21% in the next. "
            "They nearly cancel, so the timing inside 1995 is doubtful. Kept as published.",
        ),
    )
    for kind in kinds
)
