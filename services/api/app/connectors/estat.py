"""e-Stat, the Portal Site of Official Statistics of Japan: its statistical-data API (version 3).

Free application ID (https://www.e-stat.go.jp/en/mypage/view/api), sent as the `appId` query
parameter. Terms read 16 Dec 2026 (www.e-stat.go.jp/en/terms-of-use): content may be used, copied
and modified, commercial use included, with the source cited and edited content marked as edited;
numerical data are not subject to copyright. robots.txt blocks only admin and search pages. The
API answers HTTP 200 with a `RESULT.STATUS` that is not 0 when it refuses, so that is checked here.
The base class keeps the URL (and with it the key) out of errors; the raw zone stores the body.
"""

from datetime import date
from typing import Any

from app.connectors.base import HttpSource, SourceError

BASE_URL = "https://api.e-stat.go.jp"
DATA_PATH = "/rest/3.0/app/json/getStatsData"


class EstatError(SourceError):
    pass


def parse_values(body: Any) -> list[tuple[date, float]]:
    """Monthly values of a getStatsData answer, oldest first.

    A time code is `YYYY00MMMM` for a month (`2026001111` is November 2026) and `YYYY000000` for a
    whole year; years and blank cells (`-`, `***`) are skipped.
    """
    data = body.get("GET_STATS_DATA") if isinstance(body, dict) else None
    if not isinstance(data, dict):
        raise EstatError("e-stat response is not in the expected shape")
    result = data.get("RESULT") or {}
    if str(result.get("STATUS")) != "0":
        raise EstatError(f"e-stat refused the request: {str(result.get('ERROR_MSG'))[:120]}")
    inf = (data.get("STATISTICAL_DATA") or {}).get("DATA_INF") or {}
    values = inf.get("VALUE") or []
    if isinstance(values, dict):
        values = [values]
    out: dict[date, float] = {}
    for v in values:
        time = str(v.get("@time", ""))
        if len(time) != 10 or not time[:4].isdigit() or not time[6:8].isdigit():
            raise EstatError(f"e-stat time code {time!r} is not a month or year")
        month = int(time[6:8])
        if month == 0:
            continue
        cell = str(v.get("$", "")).strip()
        try:
            out[date(int(time[:4]), month, 1)] = float(cell)
        except ValueError:
            if cell in ("-", "***", "…", ""):
                continue
            raise EstatError(f"e-stat value {cell!r} for {time} is not a number") from None
    if not out:
        raise EstatError("e-stat returned no monthly values")
    return sorted(out.items())


class EstatClient(HttpSource):
    source = "estat"
    min_interval = 2.0
    error = EstatError

    def __init__(self, app_id: str, base_url: str = BASE_URL, **kwargs: Any) -> None:
        kwargs.setdefault("timeout", 90.0)
        super().__init__(base_url, **kwargs)
        self._app_id = app_id

    def stats_data(
        self, table: str, filters: dict[str, str], start: date
    ) -> list[tuple[date, float]]:
        """One series of a table: `filters` pick a code in every dimension (`cdCat01`, `cdTab`,
        `cdArea`...). The answer carries up to 100,000 cells, far more than one series."""
        params = {
            "appId": self._app_id,
            "lang": "E",
            "statsDataId": table,
            "metaGetFlg": "N",
            "cntGetFlg": "N",
            "annotationGetFlg": "N",
            "limit": "100000",
            **filters,
        }
        body = self.get_json(DATA_PATH, params, f"stats-data-{table}")
        return [(d, v) for d, v in parse_values(body) if d >= start]
