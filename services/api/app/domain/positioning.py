"""Speculative positioning metrics from COT reports.

The net position of the contract's speculative group (app/data/positioning_catalog.py: leveraged
funds for financial futures, non-commercial traders for commodities) is the classic sentiment
gauge. The COT index puts the latest net position within its range over the trailing window:
0 = the most bearish of the window, 100 = the most bullish. Readings near the extremes mark
crowded trades, which tend to be contrarian signals rather than trend confirmations.

Windows are lengths of time, not numbers of reports: the CFTC published once a week to 11 December
2026 and publishes twice a week since, so counting reports would halve every window.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from app.data.positioning_catalog import CotContract
from app.stores.positioning import Positions

COT_INDEX_WEEKS = 156  # three years
MIN_INDEX_WEEKS = 26


@dataclass(frozen=True)
class PositioningPoint:
    report_date: date
    release_date: date
    open_interest: int
    net: int
    net_pct_oi: float
    cot_index: float | None
    # Asset managers' net, in the asset's direction: financial futures only.
    asset_manager_net: int | None


def window_start(last: date, weeks: int) -> date:
    """The earliest report date in a window of `weeks` weekly reports ending at `last`. Three days
    of slack: holidays move a report's date by a day."""
    return last - timedelta(weeks=weeks - 1, days=3)


def weekly_change(points: Sequence["PositioningPoint"]) -> int | None:
    """The change in net contracts from the report about a week before the latest one."""
    if not points:
        return None
    limit = points[-1].report_date - timedelta(days=6)  # a holiday can shorten a week to six days
    before = next((p for p in reversed(points) if p.report_date <= limit), None)
    return points[-1].net - before.net if before else None


def _net(p: Positions, contract: CotContract) -> int:
    return contract.sign * (p.long - p.short)


def _asset_manager_net(p: Positions, contract: CotContract) -> int | None:
    if p.asset_mgr_long is None or p.asset_mgr_short is None:
        return None
    return contract.sign * (p.asset_mgr_long - p.asset_mgr_short)


def series(contract: CotContract, reports: Sequence[Positions]) -> list[PositioningPoint]:
    """Metrics for every report, oldest first, each computed only from reports up to it."""
    nets = [_net(p, contract) for p in reports]
    points = []
    first = 0
    for i, p in enumerate(reports):
        start = window_start(p.report_date, COT_INDEX_WEEKS)
        enough = p.report_date - timedelta(weeks=MIN_INDEX_WEEKS - 1, days=-3)
        while reports[first].report_date < start:
            first += 1
        window = nets[first : i + 1]
        lo, hi = min(window), max(window)
        index = None
        if reports[first].report_date <= enough:
            index = 50.0 if hi == lo else round(100 * (nets[i] - lo) / (hi - lo), 1)
        points.append(
            PositioningPoint(
                report_date=p.report_date,
                release_date=p.release_date,
                open_interest=p.open_interest,
                net=nets[i],
                net_pct_oi=round(100 * nets[i] / p.open_interest, 2) if p.open_interest else 0.0,
                cot_index=index,
                asset_manager_net=_asset_manager_net(p, contract),
            )
        )
    return points
