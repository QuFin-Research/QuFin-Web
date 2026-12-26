"""Business confidence: Ukraine's workbook, Hong Kong's older quarters and the OECD additions."""

import io
import zipfile
from datetime import date

import httpx
import pytest

from app.connectors.nbu import NbuClient, NbuError, parse_survey
from app.data.contract_records import BREAKS
from app.data.hk_ids import HK_BY_ID
from app.data.indicator_concepts import SERIES_CONCEPTS
from app.data.licences import licence_reason
from app.data.macro_catalog import OECD_SERIES
from app.data.ua_ids import NBU_PUBLISHER, UA_SERIES
from app.jobs import ingest_national
from app.jobs.ingest_hk import joined
from app.jobs.ingest_oecd import indicator_key
from app.jobs.probe import source_of
from app.stores.macro import MacroStore
from tests.test_macro_api import db_session  # noqa: F401  (fixture)

ROW = UA_SERIES[0].row
MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE = "http://schemas.openxmlformats.org/package/2006/relationships"


def workbook(rows: list[list[str | float | None]]) -> bytes:
    def cell(column: int, row: int, value: str | float) -> str:
        ref = f"{chr(65 + column)}{row}"
        if isinstance(value, str):
            return f'<c r="{ref}" t="str"><v>{value}</v></c>'
        return f'<c r="{ref}"><v>{value}</v></c>'

    body = "".join(
        f'<row r="{n}">'
        + "".join(cell(i, n, v) for i, v in enumerate(row) if v is not None)
        + "</row>"
        for n, row in enumerate(rows, 1)
    )
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{MAIN}" xmlns:r="{REL}"><sheets>'
            '<sheet name="main_eng" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="{PACKAGE}"><Relationship Id="rId1" Type="t" '
            'Target="worksheets/sheet1.xml"/></Relationships>',
        )
        z.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{MAIN}"><sheetData>{body}</sheetData></worksheet>',
        )
    return out.getvalue()


HEADER: list[str | float | None] = [None, "Indicator", "Q1 2008", "Q2 2008", "Q3 2008", "Q4 2008"]
GOOD = workbook([HEADER, [None, ROW, "…", 137.2, 132.9, None], [None, "Staff", 1, 2, 3, 4]])


def test_quarters_before_the_question_and_empty_ones_are_left_out():
    assert parse_survey(GOOD, ROW) == [(date(2008, 4, 1), 137.2), (date(2008, 7, 1), 132.9)]


@pytest.mark.parametrize(
    "data",
    [
        b"not a workbook",
        workbook([HEADER, [None, "Another row", 1, 2]]),
        workbook([HEADER, [None, ROW, 1], [None, ROW, 2]]),
        workbook([[None, ROW, 1]]),
        workbook([HEADER, [None, ROW, "n/a"]]),
    ],
)
def test_a_changed_workbook_is_an_error_not_a_guess(data):
    with pytest.raises(NbuError):
        parse_survey(data, ROW)


def test_ukraine_is_stored_with_a_late_release_date(db_session):  # noqa: F811
    client = NbuClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, content=GOOD)),
        sleep=lambda _s: None,
    )
    [result] = ingest_national.ingest_nbu(
        client, db_session, ["NBU_BUSINESS_OUTLOOK"], today=date(2026, 12, 26)
    )
    assert result.error is None and result.rows == 2
    series = MacroStore(db_session).get_series("NBU_BUSINESS_OUTLOOK")
    assert series.country == "UA" and series.source_name == NBU_PUBLISHER
    # 2026 Q4 comes out on 18 January 2027; QuFin dates it on the 20th.
    assert ingest_national.sg_release(UA_SERIES[0], date(2026, 10, 1)) == date(2027, 1, 20)


def test_hong_kong_joins_twelve_older_quarters_and_the_table_wins():
    spec = HK_BY_ID["CSD_BUSINESS_SITUATION"]
    assert [p for p, _ in spec.older] == [
        date(y, m, 1) for y in (2009, 2010, 2011) for m in (1, 4, 7, 10)
    ]
    assert spec.older[0][1] == -53 and spec.older[-1][1] == 2
    table = [(date(2011, 10, 1), 99.0), (date(2012, 1, 1), -9.0)]
    held = joined(spec, table, date(2011, 1, 1))
    assert held == [*spec.older[8:11], *table]
    assert joined(spec, [], date(1990, 1, 1)) == []  # an empty answer is not filled from memory
    assert ("CSD_BUSINESS_SITUATION", date(2012, 1, 1)) in {
        (b.series_id, b.effective) for b in BREAKS
    }


def test_the_oecd_additions():
    assert indicator_key("OECD_BCI_USA") == "USA.M.BCICP.IX..AA.IX..H"
    assert source_of("OECD_BCI_USA") == "oecd"
    assert SERIES_CONCEPTS["US", "OECD_BCI_USA"] == "business_confidence"
    assert "ISM" in (licence_reason("OECD_BCI_USA", None, "OECD (from national sources)") or "")
    # Michigan sentiment is stored from its own source (rule 16); Russia's surveys have stopped.
    assert not {"OECD_CCI_USA", "OECD_BCI_RUS", "OECD_CCI_RUS"} & set(OECD_SERIES)
