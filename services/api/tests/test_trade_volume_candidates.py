"""The producers' own goods trade volumes, staged beside the WTO's (rules 28, 34 and 38)."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

import io
import zipfile
from datetime import date
from types import SimpleNamespace

import httpx
import pytest

from app.connectors.base import USER_AGENT, SourceError
from app.connectors.boj_real_trade import BojRealTradeClient
from app.connectors.census_real_trade import CensusRealTradeClient
from app.connectors.dosm import DosmClient
from app.connectors.ssb import SsbClient
from app.data.candidates import TRADE_VOLUME_CANDIDATES, Candidate
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.macro_catalog import BY_ID
from app.data.taxonomy import adjustment_code
from app.data.trade_volume_ids import TRADE_VOLUME_BY_ID, TRADE_VOLUMES
from app.data.wto_ids import WTO_BY_ID
from app.domain.units import classify
from app.jobs import ingest_staged, ingest_trade_volumes, probe
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

START = date(1990, 1, 1)


def make(cls, handler):
    return cls(transport=httpx.MockTransport(handler), sleep=lambda _s: None)


def xlsx(sheet, rows):
    """A workbook with one sheet; text goes to the shared strings, as the producers write it."""
    texts = sorted({c for row in rows for c in row if isinstance(c, str) and c})

    def cell(ref, value):
        if value is None:
            return ""
        if isinstance(value, str):
            return f'<c r="{ref}" t="s"><v>{texts.index(value)}</v></c>'
        return f'<c r="{ref}"><v>{value}</v></c>'

    body = "".join(
        f'<row r="{i}">' + "".join(cell(f"{'ABC'[k]}{i}", v) for k, v in enumerate(row)) + "</row>"
        for i, row in enumerate(rows, start=1)
    )
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pack = "http://schemas.openxmlformats.org/package/2006/relationships"
    shared = "".join(f"<si><t>{t}</t></si>" for t in texts)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>'
            f'<sheet name="{sheet}" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="{pack}"><Relationship Id="rId1" Type="{rel}/worksheet" '
            'Target="worksheets/sheet1.xml"/></Relationships>',
        )
        z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{main}">{shared}</sst>')
        z.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{main}"><sheetData>{body}</sheetData></worksheet>',
        )
    return out.getvalue()


def workbook(basis="s.a., CY 2020=100, 2020 prices"):
    return xlsx(
        "Data1",
        [
            ["Monthly", "Real exports", "Real imports"],
            [None, basis, basis],
            [32843, 50, 40],  # 1 Dec 1989, before the start
            [46327, 122.1, 114.1],  # 1 Nov 2026
        ],
    )


def census_book(dollars="Chained (2017) Dollars", months=(("October", 156937),)):
    return xlsx(
        "realexp",
        [
            ["Seasonally Adjusted"],
            ["Real Exports of Goods by Principal End-Use Category"],
            [dollars],
            ["Period", None, "End-Use Commodity Category "],
            [None, "Total Census Basis (1)", "Foods, Feeds, &amp; Beverages"],
            [2025],
            ["Jan.-Dec.", 1781621, 1],
            ["November.", 149000, 2],
            ["December ", 150000, 2],
            [2026],
            ["Jan.-Oct.", 1489411, 1],
            *([name, value, 3] for name, value in months),
            ["November"],
            ["(1) Detailed data are presented on a Census basis."],
        ],
    )


CSV = (
    "date,section,exports_volume,imports_volume\n"
    "2026-10-01,overall,250.5,330.1\n2026-10-01,food,1,1\n2026-11-01,overall,260.3,334.9\n"
)


def table(values, sizes=(1, 1, 1, 2)):
    return {
        "id": ["ImpEks", "ImpEkspGr", "ContentsCode", "Tid"],
        "size": list(sizes),
        "dimension": {"Tid": {"category": {"index": {"2026K2": 0, "2026K3": 1}}}},
        "value": values,
    }


def test_the_bank_of_japan_workbook_is_read_once_and_a_changed_basis_stops_it():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, content=workbook())

    client = make(BojRealTradeClient, handler)
    assert client.series("Real exports", START) == [(date(2026, 11, 1), 122.1)]
    assert client.series("Real imports", START) == [(date(2026, 11, 1), 114.1)]
    assert len(seen) == 1
    changed = make(BojRealTradeClient, lambda _r: httpx.Response(200, content=workbook("n.s.a.")))
    with pytest.raises(SourceError, match="basis"):
        changed.series("Real exports", START)


def test_the_census_workbook_gives_months_only_and_a_changed_basis_stops_it():
    client = make(CensusRealTradeClient, lambda _r: httpx.Response(200, content=census_book()))
    assert client.series("realexp", START) == [
        (date(2025, 11, 1), 149000.0),  # written "November."
        (date(2025, 12, 1), 150000.0),
        (date(2026, 10, 1), 156937.0),
    ]
    for book, reason in (
        (census_book("Chained (2022) Dollars"), "no longer says"),
        (census_book(months=(("May", 1), ("May (R)", 2))), "twice"),
        (census_book(months=(("Mai", 1),)), "has a row"),
    ):
        broken = make(CensusRealTradeClient, lambda _r, b=book: httpx.Response(200, content=b))
        with pytest.raises(SourceError, match=reason):
            broken.series("realexp", START)


def test_malaysia_reads_the_total_only_once_and_a_repeated_month_stops_it():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, text=CSV)

    client = make(DosmClient, handler)
    assert client.series("exports_volume", START)[-1] == (date(2026, 11, 1), 260.3)
    assert client.series("imports_volume", START)[0] == (date(2026, 10, 1), 330.1)
    assert len(seen) == 1
    twice = make(DosmClient, lambda _r: httpx.Response(200, text=CSV + "2026-11-01,overall,1,1\n"))
    with pytest.raises(SourceError, match="twice"):
        twice.series("exports_volume", START)
    with pytest.raises(SourceError, match="no column"):
        client.series("volume", START)


def test_norway_asks_for_one_series_and_refuses_more():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json=table([101.0, None]))

    client = make(SsbClient, handler)
    assert client.series("08241", {"ImpEks": "2"}, START) == [(date(2026, 4, 1), 101.0)]
    assert seen[0].url.params["valueCodes[ImpEks]"] == "2"
    many = make(SsbClient, lambda _r: httpx.Response(200, json=table([1, 2, 3, 4], (2, 1, 1, 2))))
    with pytest.raises(SourceError, match="more than one"):
        many.series("08241", {}, START)


@pytest.mark.parametrize(
    ("cls", "args"),
    [
        (BojRealTradeClient, ("Real exports",)),
        (CensusRealTradeClient, ("realexp",)),
        (DosmClient, ("exports_volume",)),
        (SsbClient, ("08241", {})),
    ],
)
def test_each_client_names_itself_and_stops_after_a_refusal(cls, args):
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(403)

    client = make(cls, handler)
    for _ in range(2):
        with pytest.raises(SourceError):
            client.series(*args, START)
    assert len(seen) == 1 and seen[0].headers["user-agent"] == USER_AGENT
    assert cls.min_interval >= 2


def test_no_trade_volume_waits_in_staging():
    assert TRADE_VOLUME_CANDIDATES == ()
    for flow in ("EXPORT", "IMPORT"):
        assert BY_ID[f"SINGSTAT_{flow}_VOLUME"].source == "singstat"
        assert f"WTO_{flow}_VOLUME_SGP" not in WTO_BY_ID


def test_a_national_candidate_is_staged_never_served(db_session):
    c = Candidate(
        id="CAND_SINGSTAT_TEST", country="SG", concept="goods_export_volume", source="singstat",
        producer="original", area="SGP", serves="", flow="M451482", key="3", months=1,
        title="Goods exports, volume, SG", units="Million Singapore dollars at 2023 prices",
        adjustment="Seasonally Adjusted", dimension="external", cycle="coincident",
    )  # fmt: skip
    client = SimpleNamespace(series=lambda _flow, _key, _start: [(date(2026, 10, 1), 101.5)])
    [done] = ingest_staged.ingest(
        {"singstat": client}, db_session, [c], today=date(2026, 12, 29), sleep=lambda _s: None
    )
    store = MacroStore(db_session)
    assert (done.error, done.rows) == (None, 1)
    assert store.lifecycle_of(c.id) == "staged"
    assert c.id not in {s.meta.id for s in store.list_series()}


def test_the_served_volumes_describe_themselves_and_have_one_source():
    assert len(TRADE_VOLUMES) == 8
    for v in TRADE_VOLUMES:
        assert probe.source_of(v.id) == v.source == BY_ID[v.id].source
        assert classify(v.units, v.country, v.source).kind == v.unit_kind
        assert adjustment_code(v.adjustment)
        served = [
            sid
            for (country, sid), concept in SERIES_CONCEPTS.items()
            if (country, concept) == (v.country, v.concept) and sid in BY_ID
        ]
        assert served == [v.id]  # rule 16


def test_a_served_volume_is_stored_as_published_and_dated_late(db_session, monkeypatch):
    monkeypatch.setattr("app.domain.admission.needs_record", lambda _sid: False)
    client = make(DosmClient, lambda _r: httpx.Response(200, text=CSV))
    done, unknown = ingest_trade_volumes.ingest(
        client, db_session, ["DOSM_EXPORT_VOLUME", "SSB_EXPORT_VOLUME"], today=date(2027, 3, 1)
    )
    assert (done.error, done.rows) == (None, 2)
    held = MacroStore(db_session).as_of("DOSM_EXPORT_VOLUME")
    assert [(o.period, o.value) for o in held] == [
        (date(2026, 10, 1), 250.5),
        (date(2026, 11, 1), 260.3),
    ]
    assert unknown.error  # Norway's series is not in Malaysia's file


def test_norway_is_asked_for_the_adjusted_volume_of_all_goods():
    seen = []

    def handler(request):
        seen.append(request.url.params)
        return httpx.Response(200, json=table([101.0, None]))

    spec = TRADE_VOLUME_BY_ID["SSB_EXPORT_VOLUME"]
    got = ingest_trade_volumes.trade_observations(make(SsbClient, handler), spec, START)
    assert got == [(date(2026, 4, 1), 101.0)]
    assert seen[0]["valueCodes[ContentsCode]"] == "VolumindJus"
    assert seen[0]["valueCodes[ImpEkspGr]"] == "-"
