"""The credit line shown with every series, and the link to the publisher's data.

Each publisher states how it wants to be named; QuFin shows that wording, never a vaguer one
(rule 7, docs/licence-register.md). Formats read at the publishers' own pages:

- IMF: "Source: International Monetary Fund, <database name>, <link to the dataset>".
- World Bank (CC BY 4.0, read 22 Dec 2026): "The World Bank Group, World Development Indicators".
- Statistics Canada Open Licence (read 17 Dec 2026): "Source: Statistics Canada, <product>.
  Reproduced and distributed on an 'as is' basis with the permission of Statistics Canada."
- Swiss FSO (opendata.swiss "terms_by", read 22 Dec 2026): the source named.

Publishers without a stated format get "Source: <publisher>, <dataset>". QuFin's own changes,
comparisons and scores are marked separately (`DERIVED_NOTE`), as the IMF and the World Bank ask.
"""

from dataclasses import dataclass

DERIVED_NOTE = (
    "Changes, comparisons and scores are calculated by QuFin from these figures; the figures "
    "themselves are shown as published."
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
    "International Monetary Fund": Credit("International Monetary Fund", "https://data.imf.org"),
    "World Bank": Credit("The World Bank Group", "https://data.worldbank.org"),
    "Statistics Canada": Credit("Statistics Canada", "https://www150.statcan.gc.ca", _STATCAN),
    "Federal Statistical Office (FSO)": Credit(
        "Federal Statistical Office (FSO)", "https://www.bfs.admin.ch"
    ),
    "Bank for International Settlements": Credit(
        "Bank for International Settlements", "https://data.bis.org"
    ),
    "Eurostat": Credit("Eurostat", "https://ec.europa.eu/eurostat"),
    "OECD": Credit("OECD", "https://data-explorer.oecd.org"),
    "Organization for Economic Co-operation and Development": Credit(
        "OECD", "https://data-explorer.oecd.org"
    ),
    "Office for National Statistics (UK)": Credit(
        "Office for National Statistics", "https://www.ons.gov.uk"
    ),
    "Australian Bureau of Statistics": Credit(
        "Australian Bureau of Statistics", "https://www.abs.gov.au"
    ),
    "Reserve Bank of Australia": Credit("Reserve Bank of Australia", "https://www.rba.gov.au"),
}

# World Bank series are all World Development Indicators; the Bank's credit names the dataset.
_FIXED_DATASET = {"World Bank": "World Development Indicators"}


def credit_for(
    publisher: str | None, source_name: str | None, dataset: str | None = None
) -> tuple[str, str | None]:
    """(credit line, link) for a publisher, optionally naming the dataset the series is in."""
    key = publisher or source_name or "unknown source"
    known = CREDITS.get(key)
    name = known.name if known else key
    dataset = _FIXED_DATASET.get(key, dataset)
    line = f"Source: {name}" + (f", {dataset}" if dataset else "") + "."
    if known and known.suffix:
        line += " " + known.suffix
    return line, known.url if known else None
