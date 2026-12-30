"""The producers' own goods trade volumes, staged beside the WTO's (rules 28, 34 and 38)."""

# Fixtures imported from test_macro_api are used by name, which ruff reads as redefinition.
# ruff: noqa: F811

import io
import zipfile
from datetime import date
from types import SimpleNamespace

import httpx
import openpyxl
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
from app.domain.disclaimers import MERGED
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
    "date,exports_volume_sa,imports_volume_sa\n"
    "2015-01-01,111.9,116.4\n2026-09-01,244.0,280.0\n2026-10-01,264.0,340.0\n"
)
RELEASE_PAGE = "/portal-main/release-content/malaysia-external-trade-indices-nov2026"


def adjusted_book(imports=((2026, "OCT", 340.8), (None, "NOV", 358.8)), base="(2010=100)"):
    """The department's workbook: actual figures beside adjusted ones, the year on some rows."""
    book = openpyxl.Workbook()
    book.remove(book.active)
    exports = ((2026, "OCT", 264.8), (None, "NOV", 259.2))
    for name, values in (("Export", exports), ("Import", imports)):
        sheet = book.create_sheet(f"Jadual {name}s")
        sheet.append(
            [f"TABLE : {name.upper()} VOLUME INDICES - ACTUAL & SEASONALLY ADJUSTED {base}"]
        )
        sheet.append(
            ["PERIOD", None, None, None, "ACTUAL", None, None, None, "SEASONALLY ADJUSTED"]
        )
        for year, month, value in values:
            sheet.append([year and str(year), "x", month, None, 1.0, None, 2.0, None, value])
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def malaysia(book=None, calendar=f'<a href="{RELEASE_PAGE}">', csv=CSV, seen=None):
    book = adjusted_book() if book is None else book

    def handler(request):
        if seen is not None:
            seen.append(request)
        path = request.url.path
        if path.endswith(".csv"):
            return httpx.Response(200, text=csv)
        if path.endswith("/arc"):
            return httpx.Response(200, text=calendar)
        if path == RELEASE_PAGE:
            log = "https://www.dosm.gov.my/portal-main/release-document-log?release_document_id=7"
            link = (
                f'<a href="{log}" target="_blank"> Export & Import Seasonal Adjustment (2010=100)'
            )
            return httpx.Response(200, text=link)
        if path.endswith("release-document-log"):
            assert request.url.params["release_document_id"] == "7"
            return httpx.Response(302, headers={"location": "/uploads/file.xlsx"})
        return httpx.Response(200, content=book)

    return DosmClient(
        transport=httpx.MockTransport(handler), sleep=lambda _s: None, today=date(2026, 12, 29)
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


def test_malaysia_joins_its_file_and_the_newest_release_and_reads_both_once():
    seen = []
    client = malaysia(seen=seen)
    assert client.series("exports_volume_sa", START) == [
        (date(2015, 1, 1), 111.9),
        (date(2026, 9, 1), 244.0),
        (date(2026, 10, 1), 264.8),  # the newest release counts
        (date(2026, 11, 1), 259.2),
    ]
    assert client.series("imports_volume_sa", date(2026, 11, 1)) == [(date(2026, 11, 1), 358.8)]
    assert len(seen) == 5  # the file, the calendar, the release, its link and the workbook


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"csv": CSV + "2026-10-01,1,1\n"}, "twice"),
        ({"csv": "date,exports_volume\n"}, "no column"),
        ({"csv": CSV.replace("340.0", "240.0")}, "differ by"),
        ({"csv": "date,imports_volume_sa\n2015-01-01,1\n"}, "share no month"),
        ({"calendar": ""}, "No release"),
        ({"book": adjusted_book(base="(2015=100)")}, "2010=100"),
        ({"book": adjusted_book(imports=((2026, "NOV", 1.0), (None, "OCT", 1.0)))}, "out of order"),
        ({"book": adjusted_book(imports=((2026, "OCT", "n.a."),))}, "unreadable"),
        ({"book": b"<html>"}, "cannot be read"),
    ],
)
def test_a_changed_malaysian_file_stops_the_load(change, error):
    with pytest.raises(SourceError, match=error):
        malaysia(**change).series("imports_volume_sa", START)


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
        (DosmClient, ("exports_volume_sa",)),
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
    assert len(TRADE_VOLUMES) == 10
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


def test_malaysias_quarters_before_2015_come_from_the_wto(db_session, monkeypatch):
    monkeypatch.setattr("app.domain.admission.needs_record", lambda _sid: False)
    months = [date(y, m, 1) for y in range(2015, 2027) for m in range(1, 13)]
    full = CSV + "".join(f"{p},120.0,120.0\n" for p in months[1:140])
    done, unknown = ingest_trade_volumes.ingest(
        malaysia(csv=full),
        db_session,
        ["DOSM_EXPORT_VOLUME_SA", "SSB_EXPORT_VOLUME"],
        today=date(2027, 3, 1),
    )
    assert done.error is None
    held = {o.period: o.value for o in MacroStore(db_session).as_of("DOSM_EXPORT_VOLUME_SA")}
    older = [p for p in held if p.year < 2015]
    assert (len(older), min(older), max(older)) == (40, date(2005, 1, 1), date(2014, 10, 1))
    assert {p.month for p in older} == {1, 4, 7, 10}  # never spread over the months
    assert held[date(2005, 1, 1)] == pytest.approx(115.0239)
    assert held[date(2015, 1, 1)] == 111.9  # the department's own value is never replaced
    assert held[date(2026, 11, 1)] == 259.2
    assert unknown.error  # Norway's series is not in Malaysia's file
    assert {"DOSM_EXPORT_VOLUME_SA", "DOSM_IMPORT_VOLUME_SA", "STATCAN_IP"} <= MERGED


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


def test_norways_goods_balance_is_asked_for_in_its_own_table():
    seen = []

    def handler(request):
        seen.append(request.url)
        return httpx.Response(200, json=table([309897.0, None]))

    spec = TRADE_VOLUME_BY_ID["SSB_GOODS_BALANCE"]
    got = ingest_trade_volumes.trade_observations(make(SsbClient, handler), spec, START)
    assert got == [(date(2026, 4, 1), 309897.0)]
    assert "/tables/09672/" in seen[0].path
    assert seen[0].params["valueCodes[DriftKapita]"] == "sal.vareover"
    assert seen[0].params["valueCodes[ContentsCode]"] == "DriftsKapital"  # not the running total
    assert spec.change == "diff"  # a balance crosses zero, so no percent change


def test_norways_money_is_monthly_and_its_older_measure_is_scaled():
    body = table([1347636.0, 1355918.0])
    body["dimension"]["Tid"]["category"]["index"] = {"2008M01": 0, "2008M02": 1}
    seen = []

    def handler(request):
        seen.append(request.url)
        return httpx.Response(200, json=body)

    spec = TRADE_VOLUME_BY_ID["SSB_M3_SA"]
    got = dict(ingest_trade_volumes.trade_observations(make(SsbClient, handler), spec, START))
    assert "/tables/10948/" in seen[0].path
    assert min(got) == date(1992, 12, 1) and got[date(2008, 1, 1)] == 1347636.0
    assert got[date(2007, 12, 1)] == round(1430696 * 0.942819, 1)
    assert (spec.dimension, spec.cycle) == ("policy", "leading")
