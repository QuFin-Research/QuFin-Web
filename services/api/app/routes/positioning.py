from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from app.core.auth import DbSession
from app.core.clock import Today
from app.data.positioning_catalog import BY_SYMBOL, COT_CONTRACTS, GROUPS
from app.domain import positioning
from app.domain.freshness import Freshness
from app.jobs.check_data import cot_status
from app.schemas.freshness import DataFreshness
from app.schemas.positioning import PositioningHistory, PositioningPoint, PositioningSnapshot
from app.stores.positioning import PositioningStore

router = APIRouter(prefix="/v1/positioning", tags=["positioning"])

AsOf = Annotated[
    date | None,
    Query(alias="asOf", description="Only reports released by this date (point in time)"),
]


def get_store(session: DbSession) -> PositioningStore:
    return PositioningStore(session)


Store = Annotated[PositioningStore, Depends(get_store)]


def _freshness(f: Freshness) -> DataFreshness:
    return DataFreshness.model_validate(f, from_attributes=True)


def _point(p: positioning.PositioningPoint) -> PositioningPoint:
    return PositioningPoint.model_validate(p, from_attributes=True)


@router.get("", response_model=list[PositioningSnapshot])
def list_positioning(store: Store, today: Today, as_of: AsOf = None) -> list[PositioningSnapshot]:
    """Latest CFTC speculative positioning for every asset with ingested reports.

    `freshness.usable` is false when the next report is overdue as of `asOf` (or today).
    """
    result = []
    for contract in COT_CONTRACTS:
        reports = store.positions(contract, as_of)
        if not reports:
            continue
        points = positioning.series(contract, reports)
        result.append(
            PositioningSnapshot(
                symbol=contract.symbol,
                contract_code=contract.code,
                market_name=reports[-1].market_name,
                report=contract.report,
                group=GROUPS[contract.report],
                caveat=contract.caveat,
                latest=_point(points[-1]),
                weekly_change=positioning.weekly_change(points),
                freshness=_freshness(cot_status(reports, as_of or today).freshness),
            )
        )
    return result


@router.get("/{symbol}", response_model=PositioningHistory)
def get_positioning(
    store: Store,
    today: Today,
    symbol: Annotated[str, Path(pattern=r"^[A-Za-z0-9]{2,12}$")],
    as_of: AsOf = None,
    weeks: Annotated[int, Query(ge=1, le=1040, description="Most recent weeks to return")] = 156,
) -> PositioningHistory:
    """Positioning history; the COT index of each report uses only data up to it."""
    contract = BY_SYMBOL.get(symbol.upper())
    if contract is None:
        raise HTTPException(status_code=404, detail="No CFTC contract for that symbol")
    reports = store.positions(contract, as_of)
    if not reports:
        raise HTTPException(status_code=404, detail="No reports ingested for that symbol")
    start = positioning.window_start(reports[-1].report_date, weeks)
    points = [p for p in positioning.series(contract, reports) if p.report_date >= start]
    return PositioningHistory(
        symbol=contract.symbol,
        contract_code=contract.code,
        market_name=reports[-1].market_name,
        report=contract.report,
        group=GROUPS[contract.report],
        as_of=as_of,
        caveat=contract.caveat,
        freshness=_freshness(cot_status(reports, as_of or today).freshness),
        points=[_point(p) for p in points],
    )
