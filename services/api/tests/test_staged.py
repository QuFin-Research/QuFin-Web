"""Rule 38, staging: candidate sources are loaded and timed, never served, scored or compared."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.connectors.sdmx import SdmxError
from app.data.candidates import CANDIDATES, EURO_AREA_CANDIDATES, PREFIX, Candidate
from app.data.macro_catalog import BY_ID
from app.jobs import refresh
from app.jobs.ingest_staged import ingest, prune_staged, staging_due, stale_staged
from app.stores.candidates import CandidateStore
from app.stores.macro import MacroStore, SeriesMeta
from tests.staging import DE, plant_canary
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

FRA = Candidate(
    **{
        **DE.__dict__,
        "id": "CAND_IMF_CPI_FRA",
        "country": "FR",
        "area": "FRA",
        "serves": "ESTAT_HICP_FR",
        "key": DE.key.replace("DEU", "FRA"),
    }
)
TODAY = date(2026, 11, 20)


def months(count, last=date(2026, 9, 1)):
    end = last.year * 12 + last.month - 1
    return [date((end - i) // 12, (end - i) % 12 + 1, 1) for i in reversed(range(count))]


class FakeImf:
    """Stands in for the IMF client: no network."""

    def __init__(self, periods, fail=()):
        self.periods, self.fail, self.asked = periods, set(fail), []

    def series(self, flow, key, start):
        self.asked.append(key)
        if any(f in key for f in self.fail):
            raise SdmxError("the IMF has no such series")
        return SimpleNamespace(observations=[(p, 2.0 + i / 10) for i, p in enumerate(self.periods)])


# --- the registry ---------------------------------------------------------------------------------


def test_the_registry_holds_no_economy_eurostat_serves_and_names_the_series_it_is_timed_against():
    from app.domain.source_selection import bloc_aggregator_of

    # rule 38 (v3.5): nothing is timed against a pair Eurostat serves
    timed = [c for c in CANDIDATES if c.serves]
    assert timed and all(BY_ID[c.serves].source != "eurostat" for c in timed)
    assert not [c.id for c in timed if bloc_aggregator_of(c.country)]
    assert all(c.id.startswith(PREFIX) and BY_ID[c.serves].country == c.country for c in timed)
    [property_prices] = [c for c in timed if c.concept == "commercial_property_prices"]
    assert (property_prices.source, property_prices.serves) == ("fred", "BIS_CPP_US")
    assert property_prices.months == 3 and property_prices.key == "COMREPUSQ159N"


def test_a_candidate_is_never_a_catalog_series_and_names_the_series_it_is_timed_against():
    for c in (DE, FRA):
        assert c.id.startswith(PREFIX) and c.id not in BY_ID
        assert c.concept == "consumer_prices" and c.source == "imf" and c.producer == "global"
        assert BY_ID[c.serves].source == "eurostat"
        assert c.key.startswith(f"{c.area}.CPI.")


# --- loading without serving ----------------------------------------------------------------------


def _live_hicp_de(session):
    """The series that serves the pair, holding the canonical code a candidate must not take."""
    MacroStore(session).record_latest(
        SeriesMeta(
            "ESTAT_HICP_DE",
            "eurostat",
            "HICP, all items: annual rate of change, DE",
            "Percentage change",
            "Monthly",
            "Not Seasonally Adjusted",
            "DE",
            "inflation",
            None,
            "lagging",
        ),
        [(p, 2.9) for p in months(30)],
        lambda p: p + timedelta(days=45),
        TODAY,
    )


def test_a_candidate_is_staged_and_never_takes_the_code_of_the_series_that_serves_the_pair(
    db_session,
):
    _live_hicp_de(db_session)
    live = MacroStore(db_session).get_series("ESTAT_HICP_DE")
    assert live.canonical_code
    [result] = ingest({"imf": FakeImf(months(30))}, db_session, [DE], today=TODAY)
    assert result.error is None and result.rows == 30
    store = MacroStore(db_session)
    assert store.lifecycle_of(DE.id) == "staged"
    assert store.get_series(DE.id).canonical_code is None
    assert store.get_series("ESTAT_HICP_DE").canonical_code == live.canonical_code
    assert DE.id not in {s.meta.id for s in store.list_series()}  # not served
    assert DE.id in {s.meta.id for s in store.list_series(("staged",))}


def test_the_api_never_serves_a_staged_series(client, db_session):
    ingest({"imf": FakeImf(months(30))}, db_session, [DE], today=TODAY)
    assert client.get(f"/v1/macro/series/{DE.id}").status_code == 404
    assert DE.id not in {
        s["seriesId"] if "seriesId" in s else s["id"] for s in client.get("/v1/macro/series").json()
    }


def test_one_candidate_that_fails_does_not_stop_the_others(db_session):
    other = FRA
    results = ingest(
        {"imf": FakeImf(months(30), fail=["DEU"])}, db_session, [DE, other], today=TODAY
    )
    assert [r.error is None for r in results] == [False, True]
    assert MacroStore(db_session).lifecycle_of(other.id) == "staged"


# --- the days first read ---------------------------------------------------------------------


def test_the_day_each_period_was_first_read_is_kept_and_the_first_load_is_not_timing(db_session):
    ingest({"imf": FakeImf(months(30))}, db_session, [DE], today=TODAY)
    sightings = CandidateStore(db_session)
    assert len(sightings.sightings(DE.id)) == 30
    assert all(s.bootstrap and s.first_seen == TODAY for s in sightings.sightings(DE.id))
    assert sightings.measurable(DE.id) == []  # published before QuFin looked

    later = TODAY + timedelta(days=12)  # the IMF publishes October
    ingest({"imf": FakeImf(months(31, date(2026, 10, 1)))}, db_session, [DE], today=later)
    [october] = sightings.measurable(DE.id)
    assert october.period == date(2026, 10, 1) and october.first_seen == later
    assert not october.bootstrap
    ingest({"imf": FakeImf(months(31, date(2026, 10, 1)))}, db_session, [DE], today=later)
    assert len(sightings.sightings(DE.id)) == 31  # a period is first read once


# --- the refresh -----------------------------------------------------------------------------


def test_the_staging_step_is_planned_only_when_candidates_are_stored_and_not_loaded_today(
    db_session,
):
    assert not staging_due(db_session, TODAY, [DE.id])  # nothing staged yet
    ingest({"imf": FakeImf(months(30))}, db_session, [DE], today=TODAY)
    today = datetime.now(UTC).date()
    assert not staging_due(db_session, today, [DE.id])  # loaded today: not again (rule 28)
    assert staging_due(db_session, today + timedelta(days=1), [DE.id])
    # a staged series no candidate names is not loaded again
    assert not staging_due(db_session, today + timedelta(days=1), [])


class _Done:
    def __init__(self, code, out):
        self.returncode, self.stdout, self.stderr = code, out, ""


@pytest.mark.parametrize(("code", "status"), [(0, "ok"), (1, "overdue")])
def test_a_staging_failure_is_reported_and_never_fails_the_refresh(monkeypatch, code, status):
    out = "staged: 30 of 32 candidates loaded"
    monkeypatch.setattr(refresh.subprocess, "run", lambda *a, **k: _Done(code, out))
    step = refresh.Step(refresh.STAGING_COMMAND, "staging", ())
    result = refresh.subprocess_executor(step, 5)
    assert result.status == status and "30 of 32" in result.detail


# --- staged series no candidate names -----------------------------------------------------------


def test_staged_series_no_candidate_names_are_found_and_removed_with_their_first_reads(db_session):
    ingest({"imf": FakeImf(months(30))}, db_session, [DE, FRA], today=TODAY)
    assert stale_staged(db_session, [DE.id]) == [FRA.id]  # FRA is no longer a candidate
    assert stale_staged(db_session, [DE.id, FRA.id]) == []
    plant_canary(db_session)  # its pair is not stored here, so losing it is the owner's decision
    assert prune_staged(db_session, {FRA.id: None}, accepted=[FRA.id]) == 1
    store = MacroStore(db_session)
    assert store.lifecycle_of(FRA.id) is None and store.lifecycle_of(DE.id) == "staged"
    assert CandidateStore(db_session).sightings(FRA.id) == []
    assert len(CandidateStore(db_session).sightings(DE.id)) == 30  # the others are untouched


def test_only_staged_series_can_be_pruned(db_session):
    _live = MacroStore(db_session)
    from tests.test_measurement import _serve_hicp_de

    _serve_hicp_de(db_session, date(2026, 11, 18))
    assert (
        prune_staged(db_session, {"ESTAT_HICP_DE": None}) == 0
    )  # a served series is never touched
    assert _live.lifecycle_of("ESTAT_HICP_DE") == "live"


# --- a FRED candidate, quarterly, dated by its own first vintage ---------------------------------


class FakeFred:
    def __init__(self, vintages, fail=False):
        self._vintages, self.fail = vintages, fail

    def series(self, series_id):
        from types import SimpleNamespace

        if self.fail:
            from app.connectors.fred import FredError

            raise FredError(f"FRED has no series {series_id}")
        return SimpleNamespace(
            title="Commercial real estate prices",
            units="Percent change",
            frequency="Quarterly",
            seasonal_adjustment="Not Seasonally Adjusted",
            last_updated=None,
        )

    def vintages(self, series_id, start):
        return self._vintages


def _vintage(period, start, value, end=date(9999, 12, 31)):
    from app.stores.macro import Vintage

    return Vintage(period, start, end, value)


CPP = Candidate(
    id="CAND_FRED_CPP_US",
    country="US",
    concept="commercial_property_prices",
    source="fred",
    producer="bloc",
    area="US",
    serves="BIS_CPP_US",
    flow="",
    key="COMREPUSQ159N",
    months=3,
)


def test_a_fred_candidate_is_staged_with_its_current_values_and_first_vintage_dates(db_session):
    q1, q2 = date(2025, 10, 1), date(2026, 1, 1)
    fred = FakeFred(
        [
            _vintage(q1, date(2026, 1, 20), 1.0, date(2026, 4, 9)),
            _vintage(q1, date(2026, 4, 10), 1.5),  # revised: the current value is 1.5
            _vintage(q2, date(2026, 10, 1), 2.0),
            _vintage(date(2026, 4, 1), date(2026, 10, 1), None),  # no value: skipped
        ]
    )
    [r] = ingest({"fred": fred}, db_session, [CPP], today=TODAY)
    assert r.error is None and r.rows == 2
    store = MacroStore(db_session)
    assert store.lifecycle_of(CPP.id) == "staged"
    [summary] = [s for s in store.list_series(("staged",)) if s.meta.id == CPP.id]
    assert summary.meta.frequency == "Quarterly" and summary.last_period == q2
    assert len(CandidateStore(db_session).sightings(CPP.id)) == 2


def test_a_fred_candidate_that_fails_is_reported_not_raised(db_session):
    [r] = ingest({"fred": FakeFred([], fail=True)}, db_session, [CPP], today=TODAY)
    assert r.error and "no series" in r.error
    assert MacroStore(db_session).lifecycle_of(CPP.id) is None


def test_a_source_without_a_loader_is_reported(db_session):
    odd = Candidate(**{**CPP.__dict__, "source": "bis"})
    [r] = ingest({"bis": object()}, db_session, [odd], today=TODAY)
    assert r.error == "no loader for source bis"


# --- the BLS candidates for the US series FRED serves --------------------------------------------


def test_every_bls_candidate_names_a_us_series_fred_serves_and_its_own_bls_id():
    from app.data.indicator_concepts import SERIES_CONCEPTS

    bls = [c for c in CANDIDATES if c.source == "bls"]
    assert len(bls) == 11 and len({c.key for c in bls}) == 11
    for c in bls:
        served = BY_ID[c.serves]
        assert served.source == "fred" and served.country == c.country == "US"
        assert c.producer == "original" and c.id.startswith(PREFIX) and c.id not in BY_ID
        assert c.concept == SERIES_CONCEPTS[("US", c.serves)]
    assert {c.serves: c.months for c in bls}["ECIALLCIV"] == 3  # quarterly


class FakeBls:
    def __init__(self, observations):
        self.observations = observations
        self.asked = []

    def series(self, series_id, start_year=2000, end_year=None):
        self.asked.append((series_id, start_year))
        return self.observations


UNRATE = next(c for c in CANDIDATES if c.serves == "UNRATE")


def _store_served(session):
    MacroStore(session).replace_series(
        SeriesMeta(
            "UNRATE",
            "fred",
            "Unemployment Rate",
            "Percent",
            "Monthly",
            "Seasonally Adjusted",
            country="US",
            dimension="labour",
            last_updated=None,
            cycle="lagging",
        ),
        [_vintage(date(2026, 9, 1), date(2026, 10, 2), 4.1)],
    )


def test_a_bls_candidate_is_described_like_the_series_it_is_timed_against(db_session):
    _store_served(db_session)
    bls = FakeBls([(date(2026, 8, 1), 4.0), (date(2026, 9, 1), 4.1), (date(2026, 7, 1), None)])
    [r] = ingest({"bls": bls}, db_session, [UNRATE], today=TODAY)
    assert (
        r.error is None and r.rows == 2 and bls.asked == [(UNRATE.key, 1990)]
    )  # the default start
    store = MacroStore(db_session)
    assert store.lifecycle_of(UNRATE.id) == "staged"
    meta = store.get_series(UNRATE.id)
    assert meta.source == "bls" and meta.frequency == "Monthly" and meta.dimension == "labour"
    assert "BLS candidate" in meta.title
    assert store.lifecycle_of("UNRATE") == "live"  # the served series is untouched


def test_a_bls_candidate_is_not_loaded_while_the_series_it_describes_is_missing(db_session):
    [r] = ingest({"bls": FakeBls([(date(2026, 9, 1), 4.1)])}, db_session, [UNRATE], today=TODAY)
    assert r.error and "UNRATE is not stored" in r.error
    assert MacroStore(db_session).lifecycle_of(UNRATE.id) is None


# --- gap candidates: published by a source, held by nobody, timed against nothing ---------------


def _gaps():
    from app.data.candidates import GAP_CANDIDATES

    return GAP_CANDIDATES


def test_the_gap_candidates_are_the_probes_findings_and_describe_themselves():
    gaps = _gaps()
    assert gaps == ()  # the last four (three OECD money, Chile's output) served on 29 Dec 2026


def test_a_gap_candidate_is_for_an_economy_nothing_holds_a_series_of():
    """The pair is a gap today; once a series serves it, the candidate has done its job."""
    from app.data.indicator_concepts import SERIES_CONCEPTS

    held = {
        (country, concept) for (country, sid), concept in SERIES_CONCEPTS.items() if sid in BY_ID
    }
    assert not [c.id for c in _gaps() if (c.country, c.concept) in held]


class FakeEurostat:
    def __init__(self, fail=()):
        self.fail, self.asked = set(fail), []

    def series(self, dataset, filters, start, **kwargs):
        from app.connectors.eurostat import EurostatError

        self.asked.append((dataset, dict(filters)))
        self.kwargs = kwargs
        if filters["geo"] in self.fail:
            raise EurostatError("Eurostat returned no observations")
        return SimpleNamespace(observations=[(date(2026, 8, 1), 1.5), (date(2026, 9, 1), 1.6)])


MALTA = Candidate(  # served since 29 Dec 2026; kept here as an example of its kind
    id="CAND_ESTAT_LCI_MT", country="MT", concept="wage_growth", source="eurostat",
    producer="bloc", area="MT", serves="", flow="lc_lci_r2_q",
    key="freq=Q,s_adj=SCA,unit=I20,nace_r2=B-S,lcstruct=D1_D4_MD5,geo=MT", months=3,
    title="Labour cost index, MT", units="Index, 2020=100",
    adjustment="Seasonally and Calendar Adjusted", dimension="labour", cycle="lagging",
    frequency="Quarterly", measure="LCI",
)  # fmt: skip
HUNGARY = Candidate(  # likewise
    id="CAND_OECD_MONEY_HUN", country="HU", concept="money_supply", source="oecd",
    producer="aggregator", area="HUN", serves="", flow="OECD.SDD.STES,DSD_STES@DF_MONAGG,",
    key="HUN.M.MABM.XDC._Z.Y._Z._Z.N", title="Broad money, HU", units="Million forints",
    adjustment="Seasonally Adjusted", dimension="policy", cycle="leading",
)  # fmt: skip


def test_a_eurostat_gap_candidate_is_staged_with_its_own_description(db_session):
    fe = FakeEurostat()
    malta = MALTA
    [r] = ingest({"eurostat": fe}, db_session, [malta], today=TODAY)
    assert r.error is None and r.rows == 2
    assert fe.asked == [
        (
            "lc_lci_r2_q",
            {
                "freq": "Q",
                "s_adj": "SCA",
                "unit": "I20",
                "nace_r2": "B-S",
                "lcstruct": "D1_D4_MD5",
                "geo": "MT",
            },
        )
    ]
    store = MacroStore(db_session)
    assert store.lifecycle_of(malta.id) == "staged"
    meta = store.get_series(malta.id)
    assert meta.country == "MT" and meta.dimension == "labour" and meta.cycle == "lagging"
    assert "candidate" in meta.title and meta.units == "Index, 2020=100"
    assert len(CandidateStore(db_session).sightings(malta.id)) == 2


def test_an_oecd_gap_candidate_uses_its_own_key_and_a_missing_one_is_reported(db_session):
    class Oecd:
        def __init__(self):
            self.asked = []

        def series(self, flow, key, start):
            self.asked.append((flow, key))
            return SimpleNamespace(
                observations=[(date(2026, 8, 1), 100.0), (date(2026, 9, 1), None)]
            )

    oecd = Oecd()
    [r] = ingest({"oecd": oecd}, db_session, [HUNGARY], today=TODAY)
    assert r.error is None and r.rows == 1  # a month with no value is not stored
    assert oecd.asked == [("OECD.SDD.STES,DSD_STES@DF_MONAGG,", "HUN.M.MABM.XDC._Z.Y._Z._Z.N")]
    [bad] = ingest(
        {"eurostat": FakeEurostat(fail=["MT"])},
        db_session,
        [MALTA],
        today=TODAY,
    )
    assert bad.error and MacroStore(db_session).lifecycle_of("CAND_ESTAT_LCI_MT") is None


def test_gap_candidates_are_not_timed_and_no_decision_is_asked_of_them(db_session):
    from app.jobs.decide_sources import plan
    from app.jobs.measure_candidates import measure_all

    gaps = _gaps()
    assert measure_all(db_session, gaps, TODAY) == []  # nothing to be timed against
    assert plan(db_session, gaps, TODAY) == []


def test_euro_area_candidates_are_staged_with_exact_series_keys(db_session):
    class Eurostat:
        def __init__(self):
            self.asked = []

        def series(self, dataset, filters, start, **kwargs):
            self.asked.append((dataset, dict(filters), kwargs))
            periods = (
                [date(2026, 4, 1), date(2026, 7, 1)]
                if kwargs.get("quarterly")
                else [date(2026, 8, 1), date(2026, 9, 1)]
            )
            return SimpleNamespace(observations=[(p, 1.5) for p in periods])

    class Oecd:
        def __init__(self):
            self.asked = []

        def series(self, flow, key, start):
            self.asked.append((flow, key))
            return SimpleNamespace(observations=[(date(2026, 8, 1), 6.5), (date(2026, 9, 1), 6.5)])

    eurostat, oecd = Eurostat(), Oecd()
    results = ingest(
        {"eurostat": eurostat, "oecd": oecd},
        db_session,
        EURO_AREA_CANDIDATES,
        today=TODAY,
        sleep=lambda _: None,
    )
    assert [r.series_id for r in results] == [
        "CAND_ESTAT_UNE_EA21",
        "CAND_OECD_UNE_EA",
        "CAND_ESTAT_GDP_EA21",
    ]
    assert all(r.error is None and r.rows == 2 for r in results)
    assert eurostat.asked == [
        (
            "une_rt_m",
            {
                "freq": "M",
                "s_adj": "SA",
                "age": "TOTAL",
                "unit": "PC_ACT",
                "sex": "T",
                "geo": "EA21",
            },
            {},
        ),
        (
            "namq_10_gdp",
            {
                "freq": "Q",
                "unit": "CLV20_MNAC",
                "s_adj": "SCA",
                "na_item": "B1GQ",
                "geo": "EA21",
            },
            {"quarterly": True},
        ),
    ]
    assert oecd.asked == [
        (
            "OECD.SDD.TPS,DSD_LFS@DF_IALFS_UNE_M,",
            "EA.UNE_LF_M.PT_LF_SUB._Z.Y._T.Y_GE15._Z.M",
        )
    ]
    store = MacroStore(db_session)
    assert all(store.lifecycle_of(c.id) == "staged" for c in EURO_AREA_CANDIDATES)
    assert {c.id for c in EURO_AREA_CANDIDATES}.isdisjoint({c.id for c in CANDIDATES})
    assert {c.id for c in EURO_AREA_CANDIDATES} <= set(stale_staged(db_session))


def _bis_oecd_gaps():
    from app.data.candidates import BIS_GAP_CANDIDATES, OECD_SURVEY_GAP_CANDIDATES

    return [*BIS_GAP_CANDIDATES, *OECD_SURVEY_GAP_CANDIDATES]


def test_the_second_sweeps_gap_candidates_describe_themselves_and_leave_eurostats_economies():
    from app.domain.source_selection import bloc_aggregator_of

    gaps = _bis_oecd_gaps()
    assert (
        len(gaps) == 6 and len({c.id for c in gaps}) == 6
    )  # 22 until sixteen were served, 30 Dec 2026
    # 24 until Chile's house prices and Israel's balance sheet were served, 29 Dec 2026
    for c in gaps:
        assert c.serves == "" and c.id.startswith(PREFIX) and c.id not in BY_ID and c.measure
        assert c.title and c.units and c.adjustment and c.dimension and c.cycle and "{" not in c.key
        if c.concept in {
            "residential_property_prices",
            "business_confidence",
            "consumer_sentiment",
            "unemployment_rate",
        }:
            assert bloc_aggregator_of(c.country) is None  # Eurostat's to serve (rule 38)
    from app.data.indicator_concepts import SERIES_CONCEPTS

    held = {
        (country, concept) for (country, sid), concept in SERIES_CONCEPTS.items() if sid in BY_ID
    }
    assert not [c.id for c in gaps if (c.country, c.concept) in held]
    assert {c.id for c in gaps}.isdisjoint({c.id for c in _gaps()})


def test_a_bis_gap_candidate_is_staged_with_its_measure_and_a_wrong_answer_is_reported(db_session):
    class Bis:
        def __init__(self, series):
            self.series, self.asked = series, []

        def many(self, flow, key, start, version):
            self.asked.append((flow, key, version))
            return self.series

        def as_of(self, _flow):
            return self.written

        written = None  # the service itself answered

    cand = next(c for c in _bis_oecd_gaps() if c.id == "CAND_BIS_CBTA_KR")
    from app.data.bis_ids import MEASURES

    stated = {
        "UNIT_MEASURE": MEASURES[cand.measure].unit_measure,
        "UNIT_MULT": MEASURES[cand.measure].unit_mult,
    }
    cand_unit = SimpleNamespace(
        observations=[(date(2026, 1, 1), 5.0), (date(2026, 4, 1), None)], attributes=stated
    )
    client = Bis([cand_unit])
    [r] = ingest({"bis": client}, db_session, [cand], today=TODAY)
    assert r.error is None and r.rows == 1  # a period with no value is not stored
    assert client.asked == [(cand.flow, cand.key, "1.0")]
    meta = MacroStore(db_session).get_series("CAND_BIS_CBTA_KR")
    assert meta.country == "KR" and meta.dimension == cand.dimension and "candidate" in meta.title
    assert MacroStore(db_session).lifecycle_of("CAND_BIS_CBTA_KR") == "staged"
    two = Bis([cand_unit, cand_unit])
    [bad] = ingest({"bis": two}, db_session, [cand], today=TODAY)
    assert bad.error and "expected one" in bad.error
    # A download file (the service is down) is read only when it is newer than the last load.
    revised = SimpleNamespace(observations=[(date(2026, 1, 1), 6.0)], attributes=stated)
    client = Bis([revised])
    for age, rows in ((timedelta(days=2), 0), (-timedelta(days=1), 1)):
        client.written = datetime.now(UTC) - age
        [r] = ingest({"bis": client}, db_session, [cand], today=TODAY)
        assert (r.error, r.rows) == (None, rows)
        assert len(client.asked) == rows  # an old file already fetched is not read again


def test_the_trade_current_account_and_gdp_candidates_describe_themselves_and_respect_rule_38():
    from app.data.candidates import FLOW_GAP_CANDIDATES
    from app.data.indicator_concepts import SERIES_CONCEPTS
    from app.domain.source_selection import bloc_aggregator_of

    gaps = FLOW_GAP_CANDIDATES
    # 37 remain staged: Turkey's current account (a quarter behind) and the OECD balances.
    # Eurostat's 24 goods balances are served live (batch E) and no longer candidates.
    # 37 before the UK moved to ONS_IKBJ, 36 before India and New Zealand were served
    # (24 Dec 2026).
    # 28 before eleven OECD balances were served (29 Dec 2026).
    # 17 before the other sixteen were found held or calculable (30 Dec 2026).
    assert [c.id for c in gaps] == ["CAND_ESTAT_CA_TR"]
    held = {
        (country, concept) for (country, sid), concept in SERIES_CONCEPTS.items() if sid in BY_ID
    }
    for c in gaps:
        assert c.serves == "" and c.id.startswith(PREFIX) and c.id not in BY_ID
        assert c.title and c.units and c.adjustment and c.dimension and c.cycle
        assert (c.country, c.concept) not in held or c.source == "oecd"  # rule 16
        assert c.frequency == ("Monthly" if c.months == 1 else "Quarterly")
        assert "{" not in c.key
        if c.source == "oecd" and c.concept == "trade_balance":
            assert bloc_aggregator_of(c.country) is None  # Eurostat was not probed for it
    # the quarterly balance of payments is pinned to one series (unadjusted)
    assert all(c.key.endswith(".N") for c in gaps if c.concept in ("trade_balance",))


def test_a_quarterly_gap_candidate_is_read_by_quarter_and_dated_by_a_quarterly_rule(db_session):
    from datetime import date as d

    from app.data.candidates import FLOW_GAP_CANDIDATES

    class Eurostat:
        def __init__(self):
            self.kwargs = None

        def series(self, dataset, filters, start, **kwargs):
            self.kwargs = kwargs
            return SimpleNamespace(observations=[(d(2026, 4, 1), 1.0)])

    cand = replace(
        next(c for c in FLOW_GAP_CANDIDATES if c.id == "CAND_ESTAT_CA_TR"),
        frequency="Quarterly",
    )
    client = Eurostat()
    [r] = ingest({"eurostat": client}, db_session, [cand], today=TODAY)
    assert r.error is None and client.kwargs == {"quarterly": True}
    from app.data.eurostat_calendar import quarterly_release
    from app.data.oecd_calendar import oecd_quarterly_release

    assert quarterly_release(d(2026, 1, 1)) == d(2026, 6, 30)  # last weekday of June
    assert oecd_quarterly_release(d(2026, 1, 1)) == d(2026, 7, 15)


def test_oecd_goods_trade_balance_keeps_the_usd_million_scale():
    from app.data.gap_ids import OECD_FLOW_BY_ID
    from app.data.taxonomy import scale_of
    from app.domain.units import classify

    candidate = OECD_FLOW_BY_ID["OECD_GOODS_BALANCE_ARG"]
    unit = classify(candidate.units, candidate.country, "oecd")
    assert unit.kind == "amount_currency" and unit.currency == "USD"
    assert scale_of(candidate.units) == 1_000_000


def test_batch_c_series_are_in_the_catalog_with_a_unit_a_cycle_a_concept_and_a_decision():
    from app.data.gap_ids import (
        CHINA_FLOWS,
        EUROSTAT_SERIES,
        FX_FLOWS,
        INDIA_FLOWS,
        OECD_FLOW_SERIES,
    )
    from app.data.indicator_concepts import SERIES_CONCEPTS
    from app.data.series_units import SERIES_UNITS
    from app.data.source_baseline import BASELINE

    new = [
        s
        for s in EUROSTAT_SERIES
        if s.id.startswith(("ESTAT_GDP_", "ESTAT_CA_")) and s.id != "ESTAT_GDP_EA21"
    ]
    flows = [
        s
        for s in OECD_FLOW_SERIES
        if not s.id.startswith("OECD_BOP_")
        and s.frequency == "Quarterly"
        and s not in INDIA_FLOWS  # tests/test_india.py
        and s not in CHINA_FLOWS  # tests/test_china.py
        and s not in FX_FLOWS  # tests/test_fx_gaps.py
        and not s.id.startswith("OECD_ULC_")  # 29 Dec 2026
        and s.id != "OECD_CA_MEX"  # 29 Dec 2026
        and "_BALANCE_" not in s.id  # likewise: tests/test_older_history_joins.py
    ]
    assert len(new) == 18 and len(flows) == 18  # New Zealand's GDP left on 24 Dec 2026
    for s in [*new, *flows]:
        assert s.frequency == "Quarterly" and s.id in BY_ID
        assert SERIES_CONCEPTS[(s.country, s.id)] == s.concept
        kind, currency = SERIES_UNITS[s.id]
        assert (currency is not None) == (kind == "amount_currency")
    decided = {b.series_id: b for b in BASELINE}
    for s in new:
        assert decided[s.id].status == "confirmed" and decided[s.id].source == "eurostat"
    for s in flows:
        if s.id in {"OECD_CA_CAN", "OECD_CA_AUS", "OECD_CA_COL"}:
            assert s.id not in decided  # new pairs (12 Dec 2026): no earlier source to compare
            continue
        assert decided[s.id].status == "provisional" and decided[s.id].source == "oecd"


def test_batch_e_eurostat_goods_balances_are_catalogued_with_reviewed_metadata():
    from app.data.candidates import FLOW_GAP_CANDIDATES
    from app.data.gap_ids import BATCH_E_TRADE, EUROSTAT_SERIES
    from app.data.indicator_concepts import SERIES_CONCEPTS
    from app.data.series_units import SERIES_UNITS
    from app.data.source_baseline import BASELINE
    from app.data.taxonomy import scale_of

    assert not [c for c in FLOW_GAP_CANDIDATES if c.id.startswith("CAND_ESTAT_TRADE_")]
    series = [s for s in EUROSTAT_SERIES if s.id.startswith("ESTAT_TRADE_")]
    assert len(series) == len(BATCH_E_TRADE) == 24
    decisions = {b.series_id: b for b in BASELINE}

    for item in series:
        assert item.dataset == "ei_eteu27_2020_m"
        assert item.frequency == "Monthly"
        assert item.adjustment == "Seasonally and Working Day Adjusted"
        assert item.units == "Million euro" and item.currency == "EUR"
        assert item.unit_kind == "amount_currency"
        assert scale_of(item.units) == 1_000_000
        assert item.dimension == "external" and item.cycle == "lagging"
        assert item.change == "diff"
        assert item.id in BY_ID
        assert BY_ID[item.id].dimension == "external" and BY_ID[item.id].cycle == "lagging"
        assert SERIES_CONCEPTS[(item.country, item.id)] == "merchandise_trade_balance"
        assert SERIES_UNITS[item.id] == ("amount_currency", "EUR")
        assert decisions[item.id].status == "confirmed"
        assert decisions[item.id].source == "eurostat"


def test_a_quarterly_oecd_series_is_checked_for_missing_quarters_and_dated_by_a_quarterly_rule():
    from app.connectors.sdmx import SdmxError
    from app.jobs.ingest_oecd import _check_complete

    whole = [(date(2025, 1, 1), 1.0), (date(2025, 4, 1), 1.0), (date(2025, 7, 1), 1.0)]
    _check_complete("OECD_GDP_X", whole, 3)  # no quarter missing
    with pytest.raises(SdmxError):
        _check_complete("OECD_GDP_X", [whole[0], whole[2]], 3)


def test_the_45_eurostat_survey_series_are_served_and_no_longer_candidates():
    from app.data.candidates import SURVEY_GAP_CANDIDATES
    from app.data.eurostat_calendar import survey_release
    from app.data.gap_ids import BATCH_J_BCI, BATCH_J_CCI, EUROSTAT_SERIES
    from app.data.indicator_concepts import SERIES_CONCEPTS
    from app.data.series_units import SERIES_UNITS
    from app.data.source_baseline import BASELINE
    from app.domain.source_selection import bloc_aggregator_of

    assert SURVEY_GAP_CANDIDATES == ()  # served (batch J), so rule 16 leaves no staged copy
    assert len(BATCH_J_BCI) == 22 and len(BATCH_J_CCI) == 23
    series = [s for s in EUROSTAT_SERIES if s.id.startswith(("ESTAT_BCI_", "ESTAT_CCI_"))]
    assert len(series) == 45
    decisions = {b.series_id: b for b in BASELINE}
    for s in series:
        assert s.dataset == "ei_bssi_m_r2" and s.frequency == "Monthly" and s.id in BY_ID
        assert s.units == "Index, balance of opinions (percentage points)"
        assert SERIES_UNITS[s.id] == ("index", None)
        assert SERIES_CONCEPTS[(s.country, s.id)] == s.concept
        assert decisions[s.id].status == "confirmed" and decisions[s.id].source == "eurostat"
        assert bloc_aggregator_of(s.country) == "eurostat"
    assert {s.concept for s in series} == {"business_confidence", "consumer_sentiment"}
    # a month is dated by the last weekday of that month
    assert survey_release(date(2026, 10, 1)) == date(2026, 10, 30)


def test_no_euro_area_analogue_is_left_staged_and_an_ecb_candidate_still_loads(db_session):
    from app.data.candidates import EA_ANALOGUE_CANDIDATES
    from app.data.ecb_calendar import daily_release

    assert EA_ANALOGUE_CANDIDATES == ()  # the Eurostat seven (batch H) and the ECB four (batch I)

    class Ecb:
        def __init__(self):
            self.asked = []

        def series(self, flow, key, start):
            self.asked.append((flow, key))
            return SimpleNamespace(
                observations=[(date(2026, 11, 26), 3.0), (date(2026, 11, 27), None)]
            )

    cand = Candidate(
        id="CAND_ECB_TEST", country="EA", concept="yield_2y", source="ecb", producer="original",
        area="U2", serves="", flow="YC", key="B.U2", title="Yield", units="Percent per annum",
        adjustment="Not Seasonally Adjusted", dimension="policy", cycle="leading",
        frequency="Daily",
    )  # fmt: skip
    client = Ecb()
    [r] = ingest({"ecb": client}, db_session, [cand], today=TODAY)
    assert r.error is None and r.rows == 1  # a day with no value is not stored
    assert client.asked == [("YC", "B.U2")]
    meta = MacroStore(db_session).get_series("CAND_ECB_TEST")
    assert (
        meta.frequency == "Daily"
        and MacroStore(db_session).lifecycle_of("CAND_ECB_TEST") == "staged"
    )
    assert daily_release(date(2026, 11, 27)) == date(2026, 11, 30)  # Friday: the next business day


def test_the_four_ecb_series_are_in_the_catalog_with_a_concept_a_unit_and_a_provisional_decision():
    from app.data.indicator_concepts import CONCEPTS, SERIES_CONCEPTS
    from app.data.series_units import SERIES_UNITS
    from app.data.source_baseline import BASELINE
    from app.data.taxonomy import pillar_for
    from app.domain.units import classify
    from app.jobs.ingest_ecb import SERIES

    # The United Kingdom's index is a stand-in: tests/test_stand_ins.py.
    ids = [i for i in BY_ID if i.startswith(("YC.", "CISS.D.U2"))]
    assert len(ids) == 4 and all(i in SERIES and SERIES[i].frequency == "Daily" for i in ids)
    decided = {b.series_id: b for b in BASELINE}
    for sid in ids:
        concept = SERIES_CONCEPTS[("EA", sid)]
        assert concept in CONCEPTS and decided[sid].status == "provisional"
        assert decided[sid].source == "ecb" and decided[sid].concept == concept
        assert pillar_for("EA", sid) == "MONETARY"
    # the 2-year yield is the same indicator as the US one (rule 18); the ECB's CISS unit text reads
    assert SERIES_CONCEPTS[("EA", "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y")] == "yield_2y"
    assert SERIES_CONCEPTS[("US", "DGS2")] == "yield_2y"
    assert classify("Pure number", "EA", "ecb").kind == "index"
    assert SERIES_UNITS["CISS.D.U2.Z0Z.4F.EC.SS_CIN.IDX"] == ("index", None)


def test_the_seven_euro_area_analogues_are_in_the_catalog_with_a_concept_a_pillar_and_a_decision():
    from app.data.indicator_concepts import CONCEPTS, SERIES_CONCEPTS
    from app.data.series_units import SERIES_UNITS
    from app.data.source_baseline import BASELINE
    from app.data.taxonomy import pillar_for
    from app.domain.units import classify

    ids = [
        f"ESTAT_EA_{m}" for m in ("EMP", "RETAIL", "HHCONS", "PPI", "SERV", "CCI", "ICI")
    ]  # batch H
    assert set(ids) <= set(BY_ID)
    decided = {b.series_id: b for b in BASELINE}
    expected_pillar = {
        "employment": "LABOR", "retail_trade_volume": "CONSUMPTION",
        "real_consumer_spending": "CONSUMPTION", "total_producer_prices": "INFLATION",
        "services_prices": "INFLATION", "consumer_sentiment": "SURVEYS",
        "business_confidence": "SURVEYS",
    }  # fmt: skip
    for sid in ids:
        concept = SERIES_CONCEPTS[("EA", sid)]
        assert concept in CONCEPTS and decided[sid].status == "confirmed"
        assert decided[sid].source == "eurostat" and decided[sid].concept == concept
        assert pillar_for("EA", sid) == expected_pillar[concept]
    # the stored unit text reads as the declared unit, or the release check would flag it
    from app.data.gap_ids import EUROSTAT_BY_ID

    for sid in ids:
        spec = EUROSTAT_BY_ID[sid]
        unit = classify(spec.units, "EA", "eurostat")
        assert (unit.kind, unit.currency) == SERIES_UNITS[sid]
    # the staged copies were the same series: no candidate duplicates a served one
    from app.data.candidates import CANDIDATE_BY_ID

    assert not [i for i in ids if f"CAND_{i.removeprefix('ESTAT_')}" in CANDIDATE_BY_ID]


def test_the_euro_area_gaps_filled_on_29_dec_each_have_one_series_and_say_how_they_differ():
    from app.data.gap_ids import EUROSTAT_BY_ID
    from app.data.indicator_concepts import SERIES_CONCEPTS
    from app.data.match_quality import HISTORY_NOTES, match_of
    from app.data.series_units import SERIES_UNITS
    from app.domain.units import classify

    estat = ("LCI", "VACANCY_RATE", "BUILDING_PERMITS", "ULC", "WHOLESALE", "RETAIL_VALUE")
    ids = [f"ESTAT_EA_{m}" for m in estat] + [
        f"BSI.M.U2.Y.U.{item}.A.1.U2.{sector}.Z01.E"
        for item, sector in (("A20", "2240"), ("A21", "2250"))
    ]
    concepts = [SERIES_CONCEPTS[("EA", i)] for i in ids]
    assert len(set(concepts)) == len(ids) == 8
    held = [c for (area, sid), c in SERIES_CONCEPTS.items() if area == "EA" and sid not in ids]
    assert not set(concepts) & set(held)  # one series per economy and concept (rule 16)
    for i in ids:
        assert match_of(i).note and HISTORY_NOTES[i]
        if i in EUROSTAT_BY_ID:
            unit = classify(EUROSTAT_BY_ID[i].units, "EA", "eurostat")
            assert (unit.kind, unit.currency) == SERIES_UNITS[i]


def test_a_staged_candidate_is_asked_at_its_pairs_release_moment_at_its_suppliers_pace(
    db_session, monkeypatch
):
    from app.stores.jobs import AttemptStore
    from tests.staging import register

    register(monkeypatch, DE)
    ingest({"imf": FakeImf(months(30))}, db_session, [DE], today=TODAY)
    store, at = MacroStore(db_session), datetime(2026, 11, 20, 10, 0, tzinfo=UTC)
    moments = {DE.serves: at}

    def asked(now, blocked=()):
        attempts = AttemptStore(db_session).all()
        return refresh.staged_at_release(
            db_session, store, moments, attempts, dict.fromkeys(blocked), now
        )

    assert asked(at - timedelta(seconds=1)) == []  # not before the moment (rule 28)
    assert asked(at) == [DE.id]
    AttemptStore(db_session).record({DE.id: ""}, at)
    assert asked(at + timedelta(minutes=14)) == []  # the IMF is asked every 15 minutes
    assert asked(at + timedelta(minutes=15)) == [DE.id]
    assert asked(at + timedelta(minutes=2), blocked=["imf"]) == []  # a blocked supplier
    assert refresh.staged_at_release(db_session, store, {}, {}, {}, at) == []  # no moment


def test_the_staging_step_hands_candidate_ids_to_the_command_as_only_options(monkeypatch):
    seen = {}

    def fake_run(cmd, **_kw):
        seen["cmd"] = cmd
        return _Done(0, "staged: 1 of 1")

    monkeypatch.setattr(refresh.subprocess, "run", fake_run)
    step = refresh.Step(refresh.STAGING_COMMAND, "staging", (DE.id,))
    refresh.subprocess_executor(step, 60)
    assert seen["cmd"][-3:] == ["ingest-staged", "--only", DE.id]
