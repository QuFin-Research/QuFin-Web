"""The indicator catalog rules (RULEBOOK.md, rules 16-19). Do not loosen these."""

from collections import Counter

from app.data.indicator_concepts import (
    ACRONYMS,
    CONCEPTS,
    LOCAL_ALIASES,
    REDUNDANT,
    SERIES_CONCEPTS,
    SOURCE_REASONS,
    concept_for,
)
from app.data.macro_catalog import CATALOG
from tests.test_macro_api import db_session, ingested  # noqa: F401  (fixtures)


def test_every_series_has_a_display_name_and_plain_explanation():
    for entry in CATALOG:
        concept = concept_for(entry.country, entry.id)
        assert concept is not None, f"{entry.id} has no display name"
        assert concept.name and len(concept.name) <= 64, entry.id
        assert concept.explanation.endswith("."), entry.id
        assert len(concept.explanation) <= 120, f"{entry.id}: keep it to one plain sentence"


def test_no_duplicated_indicators_within_a_country():
    pairs = Counter((e.country, SERIES_CONCEPTS[(e.country, e.id)]) for e in CATALOG)
    duplicates = [key for key, n in pairs.items() if n > 1]
    assert not duplicates, f"two series measure the same thing: {duplicates}"
    assert len({e.id for e in CATALOG}) == len(CATALOG), "a series is listed twice"


def test_display_names_are_unique_so_users_never_see_two_identical_labels():
    names = Counter(c.name for c in CONCEPTS.values())
    assert [n for n, k in names.items() if k > 1] == []


def test_every_concept_is_used_and_every_mapping_is_in_the_catalog():
    from app.data.aliases import ALIASES
    from app.data.macro_catalog import BY_ID

    catalog = {(e.country, e.id) for e in CATALOG}
    # An alias is read, never stored (rule 16): it has a concept but is no catalog series, and the
    # series it reads is one, with the same concept.
    aliases = {(a.country, a.id) for a in ALIASES}
    assert set(SERIES_CONCEPTS) == catalog | aliases
    assert not aliases & catalog
    for alias in ALIASES:
        assert alias.target in BY_ID
        assert SERIES_CONCEPTS[(BY_ID[alias.target].country, alias.target)] == alias.concept
    assert set(SERIES_CONCEPTS.values()) == set(CONCEPTS)


def test_series_derivable_from_stored_ones_are_not_stored():
    assert not set(REDUNDANT) & {e.id for e in CATALOG}


def test_every_recorded_source_reason_describes_a_real_series_and_says_why():
    """Rule 38: a source chosen for a reason has it written down; FRED is not the default."""
    from app.data.macro_catalog import BY_ID

    assert SOURCE_REASONS
    for series_id, reason in SOURCE_REASONS.items():
        assert series_id in BY_ID, f"{series_id} has a reason but is not in the catalog"
        assert len(reason.split()) >= 4, series_id


def test_no_series_is_required_to_come_from_fred_for_being_a_us_series():
    """The retired rule 17 made FRED the US default. A US series from another source needs no
    exemption: it needs the rule 38 reason, which is a record (not a gate) in `SOURCE_REASONS`."""
    from app.data.macro_catalog import CATALOG

    sources = {e.source for e in CATALOG if e.country == "US"}
    assert {"fred", "eia", "treasury", "bis"} <= sources  # mixed, each chosen for a reason
    for e in CATALOG:
        if e.country == "US" and e.source == "bis":
            assert e.id in SOURCE_REASONS, e.id  # not an original or native source: say why


def test_api_returns_the_display_name_and_the_official_title(client, ingested):  # noqa: F811
    [series] = client.get("/v1/macro/series").json()
    assert series["name"] == "Unemployment Rate"
    assert series["concept"] == "unemployment_rate"
    assert series["title"] == "Unemployment Rate"  # official title, for the tooltip
    assert series["explanation"].endswith(".")


def test_indices_use_their_standard_name_with_the_acronym_first():
    expected = {
        "consumer_prices": "CPI – Consumer Price Index",
        "producer_prices": "PPI – Producer Price Index",
        "real_gdp": "GDP – Real Gross Domestic Product",
        "nonfarm_payrolls": "NFP – Nonfarm Payrolls",
    }
    for key, name in expected.items():
        assert CONCEPTS[key].name == name


def test_consumer_price_series_are_all_lagging_indicators():
    for series_id in ("CPIAUCSL", "CPILFESL", "CUSR0000SAS"):
        assert next(e for e in CATALOG if e.id == series_id).cycle == "lagging"


def test_every_series_has_a_business_cycle_and_a_reason_for_ours():
    from app.data.cycle_classification import QUFIN_CYCLE

    for entry in CATALOG:
        assert entry.cycle in ("leading", "coincident", "lagging"), f"{entry.id} has no cycle"
    ids = {e.id for e in CATALOG}
    assert set(QUFIN_CYCLE) <= ids, "a classification for a series not in the catalog"
    for series_id, (cycle, reason) in QUFIN_CYCLE.items():
        assert reason.endswith("."), series_id
        assert next(e for e in CATALOG if e.id == series_id).cycle == cycle


def test_the_api_reports_a_cycle_for_every_series(client, ingested):  # noqa: F811
    for series in client.get("/v1/macro/series").json():
        assert series["cycle"] in ("leading", "coincident", "lagging"), series["id"]


def test_acronym_names_use_the_global_acronym_and_its_full_name():
    for key, concept in CONCEPTS.items():
        if concept.acronym is None:
            continue
        full = concept.name.split(" – ", 1)[1]
        assert ACRONYMS.get(concept.acronym) == full, f"{key}: '{concept.name}' is not in ACRONYMS"
    assert {c.acronym for c in CONCEPTS.values() if c.acronym} <= set(ACRONYMS)


def test_local_names_never_replace_the_global_indicator_name():
    import re

    for key, concept in CONCEPTS.items():
        for alias, global_name in LOCAL_ALIASES.items():
            assert not re.search(rf"{re.escape(alias)}", concept.name), (
                f"{key}: use {global_name}, not the local name {alias}"
            )


def test_every_country_maps_its_own_version_to_the_one_global_concept():
    # The euro area's HICP and the US CPI are the same indicator to QuFin: one concept key.
    keys = {(e.country, SERIES_CONCEPTS[(e.country, e.id)]) for e in CATALOG}
    assert ("EA", "consumer_prices") in keys and ("US", "consumer_prices") in keys
    assert CONCEPTS["consumer_prices"].acronym == "CPI"


def test_api_returns_the_global_acronym(client, ingested):  # noqa: F811
    [series] = client.get("/v1/macro/series").json()
    assert "acronym" in series


def test_consumer_prices_of_the_eurostat_economies_come_from_eurostat_alone():
    """Rule 38 (19 Nov 2026): Eurostat's HICP was ahead of the IMF, BIS and FRED series for these
    economies. One source per pair (rule 16): none of the others is declared beside it."""
    from app.data.gap_ids import HICP_GEO
    from app.data.macro_catalog import BY_ID

    assert len(HICP_GEO) == 36
    for iso2, geo in HICP_GEO.items():
        series = [
            sid for (c, sid), k in SERIES_CONCEPTS.items() if c == iso2 and k == "consumer_prices"
        ]
        assert series == [f"ESTAT_HICP_{geo}"], iso2
        entry = BY_ID[f"ESTAT_HICP_{geo}"]
        assert (entry.source, entry.dimension) == ("eurostat", "inflation")
        assert entry.published_as_change and entry.change == "diff"
    for gone in (
        "IMF_CPI_PRT",
        "CP0000PTM086NEST",
        "IMF_CPI_DEU",
        "BIS_CPI_MT",
        "IMF_CPI_BEL",
        "IMF_CPI_CHE",
    ):
        assert gone not in BY_ID


def test_every_series_of_a_concept_with_variants_names_its_definition():
    """Rule 18: one global name does not make two definitions the same."""
    from app.data.series_variants import VARIANT_CONCEPTS, variant_notice, variant_of

    for (country, series_id), concept in SERIES_CONCEPTS.items():
        if concept in VARIANT_CONCEPTS:
            assert variant_of(series_id, country), series_id
    assert variant_notice("CPI", {"HICP, all items"}) is None
    notice = variant_notice("CPI", {"HICP, all items", "CPI-U, all items"})
    assert notice and "HICP" in notice and "CPI-U" in notice


def test_a_survey_concept_that_mixes_the_oecd_index_and_the_commissions_balances_is_declared():
    """The release check fails every series of a concept that mixes scales and has no declared
    basis (rule 23): joining a Commission survey to an OECD one must not take the OECD's down."""
    from app.data.gap_ids import EUROSTAT_BY_ID
    from app.jobs.check_data import comparability_reasons
    from app.stores.macro import SeriesMeta

    def meta(series_id, units, country):
        return SeriesMeta(
            id=series_id, source="x", title="t", units=units, frequency="Monthly",
            seasonal_adjustment="Seasonally Adjusted", country=country, dimension="growth",
            last_updated=None,
        )  # fmt: skip

    metas = {
        "OECD_BCI_DEU": meta("OECD_BCI_DEU", "Index, long-term average = 100", "DE"),
        "OECD_CCI_DEU": meta("OECD_CCI_DEU", "Index, long-term average = 100", "DE"),
        "UMCSENT": meta("UMCSENT", "Index 1966:Q1=100", "US"),
        "ESTAT_EA_ICI": meta("ESTAT_EA_ICI", EUROSTAT_BY_ID["ESTAT_EA_ICI"].units, "EA"),
        "ESTAT_EA_CCI": meta("ESTAT_EA_CCI", EUROSTAT_BY_ID["ESTAT_EA_CCI"].units, "EA"),
    }
    assert comparability_reasons(metas) == {}
