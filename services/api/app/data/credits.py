"""The credit line shown with every series, and the link to the publisher's data.

Each publisher states how it wants to be named; QuFin shows that wording, never a vaguer one
(rule 7, docs/licence-register.md). Formats read at the publishers' own pages:

- IMF: "Source: International Monetary Fund, <database name>, <link to the dataset>"; shown as
  "IMF" at the owner's request (short names throughout).
- World Bank (CC BY 4.0, read 22 Dec 2026): "The World Bank Group, World Development Indicators".
- Statistics Canada Open Licence (read 17 Dec 2026): "Source: Statistics Canada, <product>.
  Reproduced and distributed on an 'as is' basis with the permission of Statistics Canada."
- Singapore Open Data Licence v1.0 (read 24 Dec 2026): name the source and link the licence.
- Banco Central do Brasil (open data portal, read 24 Dec 2026): ODbL, a notice naming the licence.
- Swiss FSO (opendata.swiss "terms_by", read 22 Dec 2026): the source named.

Publishers without a stated format get "Source: <publisher>, <dataset>". QuFin's own changes,
comparisons and scores are marked separately (`DERIVED_NOTE`), as the IMF and the World Bank ask.
"""

from dataclasses import dataclass

from app.data.commodity_ids import PINK_SHEET

DERIVED_NOTE = (
    "Changes, comparisons and scores are calculated by QuFin from these figures; the figures "
    "themselves are shown as published."
)

_BOJ_API = (
    'This service uses the API provided by the "Bank of Japan Time-Series Data Search." The '
    "Bank of Japan does not guarantee the content of the service."
)


@dataclass(frozen=True)
class Credit:
    name: str  # how the publisher is named in the credit line
    url: str | None  # the publisher's data portal
    suffix: str = ""  # wording the publisher requires after the line


_STATCAN = (
    "Reproduced and distributed on an 'as is' basis with the permission of Statistics Canada."
)
CREDITS: dict[str, Credit] = {
    "International Monetary Fund": Credit("IMF", "https://data.imf.org"),
    "World Bank": Credit("World Bank", "https://data.worldbank.org"),
    "World Trade Organization": Credit("WTO", "https://stats.wto.org"),
    "Statistics Canada": Credit("StatCan", "https://www150.statcan.gc.ca", _STATCAN),
    "Federal Statistical Office (FSO)": Credit("FSO", "https://www.bfs.admin.ch"),
    "Bank for International Settlements": Credit("BIS", "https://data.bis.org"),
    "Eurostat": Credit("Eurostat", "https://ec.europa.eu/eurostat"),
    "OECD": Credit("OECD", "https://data-explorer.oecd.org"),
    "Organization for Economic Co-operation and Development": Credit(
        "OECD", "https://data-explorer.oecd.org"
    ),
    "Office for National Statistics (UK)": Credit("ONS", "https://www.ons.gov.uk"),
    "Australian Bureau of Statistics": Credit("ABS", "https://www.abs.gov.au"),
    "Banco Central do Brasil": Credit(
        "BCB",
        "https://dadosabertos.bcb.gov.br",
        "The trade balance is made available under the Open Database License (ODbL) v1.0.",
    ),
    "Singapore Department of Statistics": Credit(
        "SingStat",
        "https://tablebuilder.singstat.gov.sg",
        "Made available under the terms of the Singapore Open Data Licence version 1.0 "
        "(https://data.gov.sg/open-data-licence).",
    ),
    "Stats NZ": Credit(
        "Stats NZ",
        "https://www.stats.govt.nz",
        "This work includes Stats NZ's data which are licensed by Stats NZ for reuse under the "
        "Creative Commons Attribution 4.0 International licence.",
    ),
    "Department of Statistics Malaysia": Credit(
        "Department of Statistics Malaysia, data.gov.my, CC BY 4.0", "https://data.gov.my"
    ),
    "Statistics Sweden": Credit(
        "Statistics Sweden", "https://www.scb.se/en/finding-statistics/statistical-database/"
    ),
    "National Bureau of Statistics of the Republic of Moldova": Credit(
        "National Bureau of Statistics of Moldova, CC BY 4.0", "https://statistica.gov.md/en"
    ),
    "Central Bank of Nigeria": Credit(
        "Central Bank of Nigeria", "https://www.cbn.gov.ng/rates/inflrates.html"
    ),
    "National Bank of Ukraine": Credit("NBU", "https://bank.gov.ua/en/statistic/nbusurvey"),
    "Census and Statistics Department (C&SD)": Credit("C&SD", "https://www.censtatd.gov.hk"),
    "Hong Kong Monetary Authority (HKMA)": Credit("HKMA", "https://apidocs.hkma.gov.hk"),
    "Sveriges Riksbank": Credit("Riksbank", "https://www.riksbank.se/en-gb/statistics/"),
    "Deutsche Bundesbank": Credit("Bundesbank", "https://statistiken.bundesbank.de"),
    # Its terms ask for these words and the website address (read 26 Dec 2026).
    "National Bureau of Statistics of China": Credit(
        "NBS",
        "https://www.stats.gov.cn/english/",
        "Quoted from the website of the National Bureau of Statistics (www.stats.gov.cn).",
    ),
    "Statistics Norway": Credit("Statistics Norway", "https://www.ssb.no", "CC BY 4.0"),
    "Bank of Mexico": Credit("Bank of Mexico", "https://www.banxico.org.mx/SieInternet/"),
    "INDEC": Credit("INDEC", "https://www.indec.gob.ar", "CC BY 4.0, datos.gob.ar"),
    "INEGI": Credit("INEGI", "https://www.inegi.org.mx", "Source: INEGI, with the product named."),
    "INEGI; Bank of Mexico": Credit(
        "INEGI; Bank of Mexico", "https://www.banxico.org.mx/SieInternet/"
    ),
    "Ministry of Finance, Mexico; Bank of Mexico": Credit(
        "Mexico SHCP; Bank of Mexico", "https://www.banxico.org.mx/SieInternet/"
    ),
    "Reserve Bank of Australia": Credit("RBA", "https://www.rba.gov.au"),
    # The notice of the Bank's API asks for this text.
    "Bank of Japan": Credit("BoJ", "https://www.stat-search.boj.or.jp", _BOJ_API),
    # Joined series: the older periods come from the same API.
    "Ministry of Finance, Japan; Bank of Japan": Credit(
        "Japan MOF; BoJ",
        "https://www.stat-search.boj.or.jp",
        _BOJ_API,
    ),
}

# Short names for the publishers without a stated format; the long name stays in the data.
SHORT_NAMES: dict[str, str] = {
    "Board of Governors of the Federal Reserve System": "Federal Reserve",
    "Federal Reserve Bank of St. Louis": "St. Louis Fed",
    "Federal Reserve Bank of Philadelphia": "Philadelphia Fed",
    "Federal Reserve Bank of New York": "New York Fed",
    "Federal Reserve Bank of Dallas": "Dallas Fed",
    "Federal Reserve Bank of Chicago": "Chicago Fed",
    "U.S. Census Bureau": "Census",
    "U.S. Bureau of Labor Statistics": "BLS",
    "Bureau of Economic Analysis (US)": "BEA",
    "U.S. Bureau of Economic Analysis": "BEA",
    "U.S. Energy Information Administration": "EIA",
    "U.S. Department of the Treasury, Bureau of the Fiscal Service": "US Treasury",
    "U.S. Employment and Training Administration": "US ETA",
    "European Central Bank": "ECB",
    "Ministry of Finance, Japan": "Japan MOF",
    "Ministry of Land, Infrastructure, Transport and Tourism, Japan": "Japan MLIT",
    "Statistics Bureau of Japan": "Japan Statistics Bureau",
    "Bank of Canada": "BoC",
    "Bank of England": "BoE",
    "University of Michigan": "U. Michigan",
    "U.S. Department of Housing and Urban Development": "HUD",
    "U.S. Office of Management and Budget": "OMB",
    "JP. Cabinet Office": "Japan Cabinet Office",
    "Moody's": "Moody's",
    "Swiss National Bank": "SNB",
    "World Trade Organization": "WTO",
    "Lewis, Daniel J.; Mertens, Karel; Stock, James H.": "Lewis, Mertens and Stock",
}

# World Bank country series are all World Development Indicators; the Bank's credit names the
# dataset. Its commodity prices are a dataset of their own (`PINK_SHEET`).
_FIXED_DATASET = {"World Bank": "World Development Indicators"}


def short_name(publisher: str) -> str:
    """The short name shown in lists and credit lines (IMF, World Bank, BIS ...)."""
    known = CREDITS.get(publisher)
    if known:
        return known.name
    if publisher in SHORT_NAMES:
        return SHORT_NAMES[publisher]
    parts = [p.strip() for p in publisher.split(";")]  # "Census; BEA" for a joint source
    return "; ".join(short_name(p) if len(parts) > 1 else p for p in parts)


def credit_for(
    publisher: str | None, source_name: str | None, dataset: str | None = None
) -> tuple[str, str | None]:
    """(credit line, link) for a publisher, optionally naming the dataset the series is in."""
    key = publisher or source_name or "unknown source"
    known = CREDITS.get(key)
    name = short_name(key).rstrip(".")
    if dataset != PINK_SHEET:
        dataset = _FIXED_DATASET.get(key, dataset)
    line = f"Source: {name}" + (f", {dataset}" if dataset else "") + "."
    if known and known.suffix:
        line += " " + known.suffix
    return line, known.url if known else None
