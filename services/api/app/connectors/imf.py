"""IMF data connector (SDMX 2.1, keyless): https://data.imf.org

Used where it is the earliest eligible source (rule 38). FRED's copies of some IMF series were
chosen under old rule 17 (FRED first) and have not been re-measured.
"""

from collections.abc import Iterable
from typing import Any
from xml.etree import ElementTree as ET

from app.connectors.sdmx import SdmxClient, SdmxError
from app.connectors.xlsx_lite import XlsxError, parse_xml

BASE_URL = "https://api.imf.org/external/sdmx/2.1"
# International Liquidity (the former IFS reserves tables), checked on 7 Nov 2026.
IL_FLOW = "IMF.STA,IL,13.0.1"
# Only this reply names the last actual year of a series (its JSON leaves it out, 26 Dec 2026).
_XML = {"Accept": "application/vnd.sdmx.structurespecificdata+xml;version=2.1"}
_LAST_ACTUAL = "LATEST_ACTUAL_ANNUAL_DATA"

type Outlook = tuple[str | None, dict[int, float]]  # (last actual year as marked, year -> value)


class ImfClient(SdmxClient):
    source = "imf"
    min_interval = 1.0  # rule 28: no published limit found

    def __init__(self, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 120.0)
        # The IMF answers in SDMX-ML unless JSON is asked for in the Accept header.
        kwargs.setdefault(
            "headers", {"Accept": "application/vnd.sdmx.data+json;version=1.0.0, application/json"}
        )
        super().__init__(base_url, **kwargs)
        self._outlooks: dict[str, dict[str, Outlook]] = {}

    def outlook(self, flow: str, indicators: Iterable[str]) -> dict[str, Outlook]:
        """Every economy's yearly values for these indicators, by "AREA.INDICATOR", each with the
        IMF's mark of its last actual year. One request, kept for the life of the client."""
        key = f".{'+'.join(indicators)}.A"
        if key not in self._outlooks:
            res = self.get(f"/data/{flow}/{key}", {}, f"{flow}{key}", headers=_XML)
            try:
                self._outlooks[key] = _read_outlook(parse_xml(res.content))
            except (ET.ParseError, XlsxError, KeyError, ValueError) as exc:
                raise SdmxError(f"{flow}: not the expected XML ({type(exc).__name__})") from None
        return self._outlooks[key]


def _read_outlook(root: ET.Element) -> dict[str, Outlook]:
    marks: dict[str, str] = {}
    values: dict[str, dict[int, float]] = {}
    for node in root.iter():
        kind = node.tag.rpartition("}")[2]
        # Some groups describe an indicator or an economy alone: they carry no mark.
        if kind not in ("Group", "Series") or not {"COUNTRY", "INDICATOR"} <= node.attrib.keys():
            continue
        name = f"{node.attrib['COUNTRY']}.{node.attrib['INDICATOR']}"
        if kind == "Group" and _LAST_ACTUAL in node.attrib:
            marks[name] = node.attrib[_LAST_ACTUAL]
        if kind == "Series":
            values[name] = {
                int(o.attrib["TIME_PERIOD"]): float(o.attrib["OBS_VALUE"])
                for o in node
                if "OBS_VALUE" in o.attrib
            }
    return {name: (marks.get(name), found) for name, found in values.items()}
