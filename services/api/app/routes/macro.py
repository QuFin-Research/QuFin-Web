from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from app.core.auth import DbSession
from app.core.clock import Today
from app.data.aliases import catalog_id
from app.data.contract_records import base_year_breaks
from app.data.credits import DERIVED_NOTE, credit_for, short_name
from app.data.indicator_concepts import CONCEPTS, SERIES_CONCEPTS
from app.data.licences import COMMERCIAL_CONDITIONS, licence_reason
from app.data.macro_catalog import BY_ID, ChangeKind
from app.data.taxonomy import COUNTRY_BY_ISO2
from app.domain.changes import change_measures
from app.jobs.check_data import LAG_WINDOW, SeriesStatus, macro_status
from app.schemas.disclaimer import series_disclaimers
from app.schemas.freshness import DataFreshness, DataTimeliness
from app.schemas.macro import (
    DataCredit,
    DataCredits,
    MacroObservation,
    MacroRevision,
    MacroRevisionHistory,
    MacroSeries,
    MacroSeriesData,
    MacroSeriesSummary,
    SeriesChange,
)
from app.stores.macro import OPEN_END, MacroStore, SeriesMeta

router = APIRouter(prefix="/v1/macro", tags=["macro"])

# Enough history for a year-on-year change of a quarterly series.
CHANGE_LOOKBACK = timedelta(days=550)

SeriesId = Annotated[str, Path(pattern=r"^[A-Za-z0-9_.]{1,64}$")]


def get_store(session: DbSession) -> MacroStore:
    return MacroStore(session)


Store = Annotated[MacroStore, Depends(get_store)]


def _series(meta: SeriesMeta) -> MacroSeries:
    key = SERIES_CONCEPTS.get((meta.country, meta.id))
    if key is None:  # every catalog series has a concept (tests/test_indicator_concepts.py)
        raise HTTPException(status_code=404, detail="Series not in the catalog")
    concept = CONCEPTS[key]
    fields = {f: getattr(meta, f) for f in _META_FIELDS}
    entry = BY_ID.get(catalog_id(meta.id))
    if entry is not None:  # the catalog is the source of truth, so a re-tag needs no re-load
        fields["cycle"] = entry.cycle
    country = COUNTRY_BY_ISO2.get(meta.country)
    credit, credit_url = credit_for(meta.publisher, meta.source_name, meta.release_name)
    return MacroSeries(
        **fields,
        credit=credit,
        credit_url=credit_url,
        licence_pending=licence_reason(meta.id, meta.publisher, meta.source_name),
        disclaimers=series_disclaimers(meta.id),
        country_iso3=country.iso3 if country else None,
        name=concept.name,
        explanation=concept.explanation,
        concept=key,
        acronym=concept.acronym,
    )


_META_FIELDS = (
    "id",
    "source",
    "title",
    "units",
    "frequency",
    "seasonal_adjustment",
    "country",
    "dimension",
    "cycle",
    "last_updated",
    "source_name",
    "publisher",
    "release_name",
    "unit_kind",
    "currency",
    "canonical_code",
    "pillar",
)


def _require(store: MacroStore, series_id: str) -> SeriesMeta:
    meta = store.get_series(series_id.upper())
    # Staged and retired series are never served as current (rules 16 and 38).
    if meta is None or store.lifecycle_of(meta.id) != "live":
        raise HTTPException(status_code=404, detail="Series not ingested")
    return meta


@router.get("/credits", response_model=DataCredits)
def data_credits(store: Store) -> DataCredits:
    """Every publisher behind the live series, with its credit line and data portal."""
    counts: dict[str, list] = {}  # short name -> [credit line, link, series, licence-tagged series]
    for s in store.list_series():
        if store.lifecycle_of(s.meta.id) != "live":
            continue
        name = s.meta.publisher or s.meta.source_name or "unknown source"
        short = short_name(name)  # two spellings of one publisher are one row
        if short not in counts:
            counts[short] = [*credit_for(name, s.meta.source_name), 0, 0]
        counts[short][2] += 1
        if licence_reason(s.meta.id, s.meta.publisher, s.meta.source_name):
            counts[short][3] += 1
    rows = [
        DataCredit(
            publisher=short,
            credit=line,
            credit_url=url,
            series=n,
            licence_series=lic,
            commercial_condition=COMMERCIAL_CONDITIONS.get(short),
        )
        for short, (line, url, n, lic) in counts.items()
    ]
    rows.sort(key=lambda r: (-r.series, r.publisher))
    return DataCredits(derived_note=DERIVED_NOTE, publishers=rows)


@router.get("/series", response_model=list[MacroSeriesSummary])
def list_series(store: Store, today: Today) -> list[MacroSeriesSummary]:
    """Macro series in the point-in-time store, with their coverage and release status.

    `freshness.usable` is false for a series that is overdue or discontinued; it must not be
    treated as current data.
    """
    releases = store.first_releases(today - LAG_WINDOW)
    latest = store.latest_values(today - CHANGE_LOOKBACK)
    return [
        MacroSeriesSummary(
            **_series(s.meta).model_dump(),
            ingested_at=s.ingested_at,
            first_period=s.first_period,
            last_period=s.last_period,
            vintage_rows=s.vintage_rows,
            change_kind=_change_kind(s.meta.id),
            published_as_change=bool(
                BY_ID.get(catalog_id(s.meta.id))
                and BY_ID[catalog_id(s.meta.id)].published_as_change
            ),
            changes=_changes(s.meta, latest.get(s.meta.id, [])),
            **_status(
                s.meta, macro_status(s.meta, s.last_period, releases.get(s.meta.id, {}), today)
            ),
        )
        for s in store.list_series(aliases=True)
        # Only catalog series: a series removed from the catalog is never shown.
        if (s.meta.country, s.meta.id) in SERIES_CONCEPTS
    ]


def _change_kind(series_id: str) -> ChangeKind:
    entry = BY_ID.get(catalog_id(series_id))
    return entry.change if entry else "diff"


def _changes(meta: SeriesMeta, recent: list[tuple[date, float | None]]) -> list[SeriesChange]:
    """Latest moves within one vintage: `recent` holds values as published on one day."""
    return [
        SeriesChange(horizon=c.horizon, value=c.value, unit=c.unit)
        for c in change_measures(
            recent,
            meta.frequency,
            _change_kind(meta.id),
            base_year_breaks(meta.id),
        )
    ]


def _status(meta: SeriesMeta, status: SeriesStatus) -> dict:
    entry = BY_ID.get(catalog_id(meta.id))
    return {
        "freshness": DataFreshness.model_validate(status.freshness, from_attributes=True),
        "timeliness": DataTimeliness(
            weight=status.timeliness.weight,
            source_lag_days=status.timeliness.source_lag_days,
            fred_delay_days=status.timeliness.fred_delay_days,
            days_after_period_end=status.timeliness.days_after_period_end,
            latest_source_release=status.latest_source_release,
            latest_fred_release=status.latest_fred_release,
            delay_note=(entry.delay_note if entry else None) or meta.delay_notice,
        ),
    }


@router.get("/series/{series_id}", response_model=MacroSeriesData)
def get_series(
    store: Store,
    today: Today,
    series_id: SeriesId,
    as_of: Annotated[
        date | None,
        Query(alias="asOf", description="Show the data as published on this date"),
    ] = None,
    start: Annotated[date | None, Query(description="First period")] = None,
    end: Annotated[date | None, Query(description="Last period")] = None,
) -> MacroSeriesData:
    """The series as it was known on `asOf` (point in time), or the latest values.

    Use `asOf` in backtests and scorecards: it only returns what had been published by that
    date, so later revisions cannot leak into past decisions.
    """
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="start must not be after end")
    meta = _require(store, series_id)
    vintages = store.as_of(meta.id, as_of, start, end)
    releases = store.first_releases(today - LAG_WINDOW, meta.id).get(meta.id, {})
    status = macro_status(meta, store.last_period(meta.id), releases, today)
    return MacroSeriesData(
        series=_series(meta),
        **_status(meta, status),
        changes=_changes(
            meta,
            [
                (v.period, v.value)
                for v in store.as_of(meta.id, as_of, start=(as_of or today) - CHANGE_LOOKBACK)
            ],
        ),
        as_of=as_of,
        observations=[
            MacroObservation(period=v.period, value=v.value, realtime_start=v.realtime_start)
            for v in vintages
        ],
    )


@router.get("/series/{series_id}/revisions", response_model=MacroRevisionHistory)
def get_revisions(
    store: Store,
    series_id: SeriesId,
    period: Annotated[date, Query(description="The observation period, e.g. 2026-09-01")],
) -> MacroRevisionHistory:
    """Every published value of one period, from first release to the latest revision."""
    meta = _require(store, series_id)
    revisions = store.revisions(meta.id, period)
    if not revisions:
        raise HTTPException(status_code=404, detail="No observation for that period")
    return MacroRevisionHistory(
        data="live",
        series=_series(meta),
        period=period,
        revisions=[
            MacroRevision(
                realtime_start=v.realtime_start,
                realtime_end=None if v.realtime_end == OPEN_END else v.realtime_end,
                value=v.value,
            )
            for v in revisions
        ],
    )
