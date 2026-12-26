"""The macro store with each series read once and kept, for replaying many past dates.

A score on one past date reads every vintage of every scored series. Doing that for 175 months asks
the database the same question thousands of times; this answers from memory with the same rows, so
the result is the same (tests/test_quant_pack.py compares them). Read-only, and only for one run:
it does not see a load made after a series was read.
"""

from bisect import bisect_left
from collections.abc import Sequence
from datetime import date

from sqlalchemy import select

from app.data.aliases import ALIAS_BY_ID
from app.stores.macro import OPEN_END, MacroObservationRow, MacroStore, SeriesMeta, Vintage


class ReplayStore(MacroStore):
    def _all(self, series_id: str) -> tuple[list[date], list[Vintage]]:
        cache: dict[str, tuple[list[date], list[Vintage]]] = self.__dict__.setdefault("_rows", {})
        if series_id not in cache:
            row = MacroObservationRow
            query = (
                select(row.period, row.realtime_start, row.realtime_end, row.value)
                .where(row.series_id == series_id)
                .order_by(row.period, row.realtime_start)
            )
            rows = [Vintage(*r) for r in self.session.execute(query)]
            cache[series_id] = [v.period for v in rows], rows
        return cache[series_id]

    def get_series(self, series_id: str) -> SeriesMeta | None:
        cache: dict[str, SeriesMeta | None] = self.__dict__.setdefault("_metas", {})
        if series_id not in cache:
            cache[series_id] = super().get_series(series_id)
        return cache[series_id]

    def as_of(
        self,
        series_id: str,
        as_of: date | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> Sequence[Vintage]:
        alias = ALIAS_BY_ID.get(series_id)
        if alias is not None:
            series_id = alias.target
            start = max(start, alias.effective_from) if start else alias.effective_from
        periods, rows = self._all(series_id)
        rows = rows[bisect_left(periods, start) if start else 0 :]
        day = as_of or OPEN_END
        return [
            v
            for v in rows
            if v.realtime_start <= day <= v.realtime_end and (end is None or v.period <= end)
        ]

    def first_releases(
        self, since: date, series_id: str | None = None
    ) -> dict[str, dict[date, date]]:
        if series_id is None or series_id in ALIAS_BY_ID:
            return super().first_releases(since, series_id)
        cache: dict[str, dict[date, date]] = self.__dict__.setdefault("_first", {})
        if series_id not in cache:
            first: dict[date, date] = {}
            for v in self._all(series_id)[1]:
                first.setdefault(v.period, v.realtime_start)
            cache[series_id] = first
        found = {p: r for p, r in cache[series_id].items() if p >= since}
        return {series_id: found} if found else {}
