"""Tier 3 of the source cascade (Rule 37): each economy's official national portals.

Where FRED (tier 1) and the multilateral aggregators (tier 2) lack an indicator or only have a
frozen mirror, QuFin goes to the country's statistics office or central bank. This registry says
which portals those are, how to authenticate, and what has actually been checked. Nothing here is
a connector: a portal gets one only after its terms and limits are read and recorded in
`docs/data-connections.md` and `docs/licence-register.md` (rules 7 and 28).

Three dates keep the record honest:

- `registered` is when the entry was written (13 Nov 2026), from general knowledge of the portals;
- `terms_checked` is when a person or this project read the supplier's terms (None until then);
- `endpoint_verified` is when a live request to the API succeeded (None until then).

`env_var` names the `.env` setting a `free_key` portal needs. QuFin's naming is used, so the names
are exact; the registration page of each supplier was not looked up.
"""

from dataclasses import dataclass, replace
from datetime import date
from typing import Literal

AuthType = Literal["keyless", "free_key", "bulk_file"]
REGISTERED = date(2026, 11, 13)


@dataclass(frozen=True)
class Portal:
    name: str
    base_url: str
    auth_type: AuthType
    env_var: str | None = None  # the .env setting, for free_key portals
    terms_checked: date | None = None
    endpoint_verified: date | None = None
    note: str = ""


@dataclass(frozen=True)
class CountrySources:
    iso3: str
    statistics_office: Portal
    central_bank: Portal | None = None
    registered: date = REGISTERED


def _p(
    name: str,
    url: str,
    auth: AuthType,
    env: str | None = None,
    *,
    terms: date | None = None,
    verified: date | None = None,
    note: str = "",
) -> Portal:
    return Portal(name, url, auth, env, terms, verified, note)


_CHECKED = date(2026, 11, 13)
_ADDED = date(2026, 11, 21)
_FROM_TABLE = "registered from the supplier table of 21 Nov 2026; not verified"
_SOURCES: tuple[CountrySources, ...] = (
    CountrySources(
        "USA",
        _p(
            "BLS, BEA and Census",
            "https://api.bls.gov/publicAPI/v2",
            "free_key",
            "QUFIN_BLS_API_KEY",
            note="BLS key optional; BEA key is QUFIN_BEA_API_KEY; FRED comes first (tier 1)",
        ),
        _p(
            "Federal Reserve (via FRED)",
            "https://api.stlouisfed.org/fred",
            "free_key",
            "QUFIN_FRED_API_KEY",
        ),
    ),
    CountrySources(
        "GBR",
        _p(
            "Office for National Statistics",
            "https://www.ons.gov.uk",
            "keyless",
            terms=_CHECKED,
            verified=_CHECKED,
            note="in use: unemployment, GDP, core CPI, goods trade",
        ),
        _p(
            "Bank of England",
            "https://www.bankofengland.co.uk/boeapps/database",
            "keyless",
            verified=_ADDED,
            note="connector `boe` (IADB CSV), verified on M4; terms not read",
        ),
    ),
    CountrySources(
        "FRA",
        _p("INSEE", "https://api.insee.fr", "free_key", "QUFIN_INSEE_API_KEY"),
        _p(
            "Banque de France Webstat",
            "https://webstat.banque-france.fr",
            "free_key",
            "QUFIN_BDF_API_KEY",
        ),
    ),
    CountrySources(
        "DEU",
        _p(
            "Destatis GENESIS",
            "https://www-genesis.destatis.de/genesisWS",
            "free_key",
            "QUFIN_DESTATIS_API_KEY",
        ),
        _p(
            "Deutsche Bundesbank",
            "https://api.statistiken.bundesbank.de",
            "keyless",
            terms=date(2026, 12, 26),
            verified=date(2026, 12, 26),
            note="connector `bundesbank` (SDMX CSV); in use: 2-year Federal securities yield",
        ),
    ),
    CountrySources(
        "ITA",
        _p("ISTAT", "https://esploradati.istat.it/SDMXWS", "keyless"),
        _p("Banca d'Italia", "https://infostat.bancaditalia.it", "bulk_file"),
    ),
    CountrySources(
        "AUS",
        _p(
            "Australian Bureau of Statistics",
            "https://data.api.abs.gov.au",
            "keyless",
            verified=_ADDED,
            note="connector `abs` (SDMX), verified on the CPI; terms not read",
        ),
        _p(
            "Reserve Bank of Australia",
            "https://www.rba.gov.au/statistics",
            "keyless",
            verified=_ADDED,
            note="connector `rba` (CSV tables), verified on D3; the site refuses an unnamed "
            "client; terms not read",
        ),
    ),
    CountrySources(
        "CAN",
        _p(
            "Statistics Canada",
            "https://www150.statcan.gc.ca/t1/wds/rest",
            "keyless",
            note="no connector: on 21 Nov 2026 the API answered a named client with a security "
            "challenge (403); rule 28 forbids getting round it, so Canada comes from the "
            "aggregators until StatCan allows access",
        ),
        _p(
            "Bank of Canada Valet",
            "https://www.bankofcanada.ca/valet",
            "keyless",
            verified=_ADDED,
            note="connector `bankofcanada`, verified on the Bank Rate; terms not read",
        ),
    ),
    CountrySources(
        "JPN",
        _p("e-Stat", "https://api.e-stat.go.jp", "free_key", "QUFIN_ESTAT_APP_ID"),
        _p("Bank of Japan", "https://www.stat-search.boj.or.jp", "bulk_file"),
    ),
    CountrySources(
        "MEX",
        _p("INEGI", "https://www.inegi.org.mx/app/api", "free_key", "QUFIN_INEGI_API_KEY"),
        _p(
            "Banxico SIE",
            "https://www.banxico.org.mx/SieAPIRest",
            "free_key",
            "QUFIN_BANCO_DE_MEXICO_API_KEY",
        ),
    ),
    CountrySources(
        "KOR",
        _p("KOSIS", "https://kosis.kr/openapi", "free_key", "QUFIN_KOSIS_API_KEY"),
        _p("Bank of Korea ECOS", "https://ecos.bok.or.kr/api", "free_key", "QUFIN_ECOS_API_KEY"),
    ),
    CountrySources(
        "TUR",
        _p("TurkStat", "https://data.tuik.gov.tr", "bulk_file"),
        _p("CBRT EVDS", "https://evds2.tcmb.gov.tr/service/evds", "free_key", "QUFIN_EVDS_API_KEY"),
    ),
    CountrySources(
        "BRA",
        _p("IBGE SIDRA", "https://apisidra.ibge.gov.br", "keyless"),
        _p(
            "Banco Central do Brasil SGS",
            "https://api.bcb.gov.br",
            "keyless",
            verified=_CHECKED,
            note="in use: unemployment (24369) and goods trade balance (22707); terms not read",
        ),
    ),
    # Neither site answered from this machine on 24 Dec 2026 (rbi.org.in: 403), so India is
    # served from the OECD, the IMF and FRED (`imf_flow_ids.py`). Retry before any India change.
    CountrySources(
        "IND",
        _p("MoSPI", "https://mospi.gov.in", "bulk_file"),
        _p("Reserve Bank of India DBIE", "https://data.rbi.org.in", "bulk_file"),
    ),
    CountrySources(
        "ZAF",
        _p("Statistics South Africa", "https://www.statssa.gov.za", "bulk_file"),
        _p("South African Reserve Bank", "https://www.resbank.co.za", "bulk_file"),
    ),
    CountrySources(
        "CHN",
        _p(
            "National Bureau of Statistics",
            "https://www.stats.gov.cn/english/PressRelease/",
            "bulk_file",
            terms=date(2026, 12, 26),
            verified=date(2026, 12, 26),
            note="connector `nbs` reads the monthly release pages; its database "
            "(data.stats.gov.cn) refuses automated requests; in use: output growth, retail sales",
        ),
        _p("People's Bank of China", "http://www.pbc.gov.cn", "bulk_file"),
    ),
    CountrySources(
        "SGP",
        _p(
            "SingStat Table Builder",
            "https://tablebuilder.singstat.gov.sg",
            "keyless",
            terms=date(2026, 12, 24),
            verified=_CHECKED,
            note="connector `singstat`; Singapore Open Data Licence v1.0 read 24 Dec 2026, "
            "commercial use allowed; in use: 34 series (app/data/sg_ids.py and unemployment)",
        ),
        _p(
            "Monetary Authority of Singapore",
            "https://eservices.mas.gov.sg/apimg-portal",
            "free_key",
            "QUFIN_MAS_API_KEY",
        ),
    ),
    CountrySources(
        "SAU",
        _p("GASTAT", "https://www.stats.gov.sa", "bulk_file"),
        _p("SAMA", "https://www.sama.gov.sa", "bulk_file"),
    ),
    CountrySources(
        "NOR",
        _p("Statistics Norway", "https://data.ssb.no/api", "keyless"),
        _p("Norges Bank", "https://data.norges-bank.no/api", "keyless"),
    ),
    CountrySources(
        "CHE",
        _p(
            "Federal Statistical Office",
            "https://disseminate.stats.swiss/rest",
            "keyless",
            terms=date(2026, 12, 22),
            verified=date(2026, 12, 22),
            note="connector `fso` (SDMX CSV), terms: open use, source named (opendata.swiss "
            "terms_by); in use: turnover, job vacancies, jobs",
        ),
        _p(
            "Swiss National Bank",
            "https://data.snb.ch/api",
            "keyless",
            terms=date(2026, 12, 22),
            verified=date(2026, 12, 22),
            note="connector `snb`; terms read 22 Dec 2026: non-commercial use only (snb.ch "
            "copyright page), allowed under the declared non-commercial use, tagged License; "
            "in use: current account, goods balance, M3, 3-month rate",
        ),
    ),
    CountrySources(
        "NZL",
        _p("Stats NZ", "https://www.stats.govt.nz", "bulk_file"),  # CSV files, connected
        # robots.txt bars AI agents by name (read 24 Dec 2026), so it was not read for this
        # project; an ordinary program is allowed, which is the owner's decision to make.
        _p("Reserve Bank of New Zealand", "https://www.rbnz.govt.nz/statistics", "bulk_file"),
    ),
    CountrySources(
        "ARG",
        _p("INDEC (Series de Tiempo)", "https://apis.datos.gob.ar/series", "keyless"),
        _p("BCRA", "https://api.bcra.gob.ar", "keyless"),
    ),
    CountrySources(
        "CHL",
        _p("Instituto Nacional de Estadisticas", "https://www.ine.gob.cl", "bulk_file"),
        _p(
            "Banco Central de Chile BDE",
            "https://si3.bcentral.cl/SieteRestWS",
            "free_key",
            "QUFIN_BCCH_API_KEY",
        ),
    ),
    CountrySources(
        "COL",
        _p("DANE", "https://www.dane.gov.co", "bulk_file"),
        _p("Banco de la Republica", "https://www.banrep.gov.co", "bulk_file"),
    ),
)
_ADDED_SOURCES = (
    CountrySources(
        "EMU",
        _p(
            "Eurostat",
            "https://ec.europa.eu/eurostat",
            "keyless",
            note="in use; served first (rule 38)",
        ),
        _p("European Central Bank", "https://data-api.ecb.europa.eu", "keyless", note="in use"),
    ),
    CountrySources(
        "SWE",
        _p("Statistics Sweden (SCB)", "https://api.scb.se", "keyless", note=_FROM_TABLE),
        _p(
            "Sveriges Riksbank",
            "https://api.riksbank.se",
            "keyless",
            terms=date(2026, 12, 26),
            verified=date(2026, 12, 26),
            note="connector `riksbank` (JSON), a key only raises the call limit; in use: 2-year "
            "government bond yield",
        ),
    ),
    CountrySources(
        "DNK",
        _p("Statistics Denmark (StatBank)", "https://api.statbank.dk", "keyless", note=_FROM_TABLE),
        _p("Danmarks Nationalbank", "https://www.nationalbanken.dk", "keyless", note=_FROM_TABLE),
    ),
    CountrySources(
        "CZE",
        _p(
            "Czech Statistical Office (CZSO)",
            "https://data.csu.gov.cz",
            "keyless",
            note=_FROM_TABLE,
        ),
        _p("Czech National Bank", "https://api.cnb.cz", "keyless", note=_FROM_TABLE),
    ),
    CountrySources(
        "HUN",
        _p(
            "Hungarian Central Statistical Office (KSH)",
            "https://www.ksh.hu",
            "bulk_file",
            note=_FROM_TABLE,
        ),
        _p("Magyar Nemzeti Bank", "https://www.mnb.hu", "keyless", note=_FROM_TABLE),
    ),
    CountrySources(
        "POL",
        _p(
            "Statistics Poland (GUS BDL)",
            "https://bdl.stat.gov.pl/api",
            "keyless",
            note=_FROM_TABLE,
        ),
        _p("Narodowy Bank Polski", "https://api.nbp.pl", "keyless", note=_FROM_TABLE),
    ),
    CountrySources(
        "HKG",
        _p(
            "Census and Statistics Department",
            "https://www.censtatd.gov.hk/api",
            "keyless",
            note="connector `censtatd`; web table API, no terms page found 23 Dec 2026, tagged "
            "License; in use: real GDP, consumer prices, unemployment, employment, retail sales",
        ),
        _p(
            "Hong Kong Monetary Authority",
            "https://api.hkma.gov.hk",
            "keyless",
            note="connector `hkma`; terms read 23 Dec 2026: API free, commercial use allowed with "
            "the HKMA named; in use: 3-month HIBOR (end of month)",
        ),
    ),
    CountrySources(
        "IDN",
        _p(
            "Statistics Indonesia (BPS)",
            "https://webapi.bps.go.id",
            "free_key",
            "QUFIN_BPS_API_KEY",
            note=_FROM_TABLE,
        ),
        _p("Bank Indonesia", "https://www.bi.go.id", "bulk_file", note=_FROM_TABLE),
    ),
    CountrySources(
        "RUS",
        _p(
            "Rosstat",
            "https://rosstat.gov.ru",
            "bulk_file",
            note=_FROM_TABLE + "; owner decision before any use: sanctions and licensing",
        ),
        _p(
            "Central Bank of the Russian Federation",
            "https://www.cbr.ru",
            "bulk_file",
            note=_FROM_TABLE + "; owner decision before any use",
        ),
    ),
)
_SOURCES = (*_SOURCES, *(replace(c, registered=_ADDED) for c in _ADDED_SOURCES))
COUNTRY_SOURCES: dict[str, CountrySources] = {c.iso3: c for c in _SOURCES}

# Regional and multilateral portals used where a country has no registered national one.
SUPRANATIONAL: dict[str, Portal] = {
    "ECB": _p(
        "ECB Data Portal",
        "https://data-api.ecb.europa.eu",
        "keyless",
        note="in use for the euro area; terms not read",
    ),
    "UNECE": _p("UNECE Statistical Database", "https://w3.unece.org/PXWeb", "keyless"),
    "WTO": _p("WTO Stats API", "https://api.wto.org", "free_key", "QUFIN_WTO_API_KEY"),
}


def portal_label(iso3: str) -> str:
    """The Tier 3 portal to try for a country, with what is known about it (for the doctor)."""
    entry = COUNTRY_SOURCES.get(iso3)
    if entry is None:
        return "no national portal registered; UNECE and WTO portals"
    names = [entry.statistics_office.name]
    if entry.central_bank is not None:
        names.append(entry.central_bank.name)
    checked = entry.statistics_office.terms_checked
    return f"{' / '.join(names)}; registered {entry.registered}; terms " + (
        f"checked {checked}" if checked else "not yet read"
    )


def free_key_variables() -> dict[str, str]:
    """The `.env` settings the registered free_key portals need, by portal name."""
    portals = [p for c in _SOURCES for p in (c.statistics_office, c.central_bank) if p]
    return {p.name: p.env_var for p in portals if p.auth_type == "free_key" and p.env_var}
