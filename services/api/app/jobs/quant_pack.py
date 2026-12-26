"""The quant pack: the US scorecard as it was known on each date, its bias gate and one fixed test.

`uv run python -m app.cli analyst-pack --scorecard`. It shows weights and scores of single
indicators, so it is part of the recipe (rule 20) and stays in `private/`.

The test against the dollar is fixed here before its result is read: the overall score, two horizons
and one market. Trying more scores, dates or markets until one looks good proves nothing.
"""

import statistics
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.data.market_views import DOLLAR_INDEX
from app.domain.scorecard import PILLARS, Scorecard, build_scorecard
from app.domain.versioning import SCORECARD_VERSION, catalog_version
from app.jobs.analyst_pack import number, table
from app.jobs.scorecard import MAX_MEAN_BIAS, IndicatorStatus, bias_backtest, indicator_statuses
from app.stores.macro import MacroStore
from app.stores.replay import ReplayStore

START = date(2012, 1, 1)  # as the bias gate: most scored indicators have a score by then
COMPLETE = timedelta(days=150)  # the gate reads each month again 120 days later
HORIZONS = (1, 3)  # months


@dataclass(frozen=True)
class Day:
    on: date
    card: Scorecard
    statuses: tuple[IndicatorStatus, ...]


def add_months(day: date, months: int) -> date:
    y, m = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(y, m + 1, 1)


def month_starts(start: date, end: date) -> list[date]:
    found, day = [], start.replace(day=1)
    while day <= end:
        found.append(day)
        day = add_months(day, 1)
    return found


def replay(store: MacroStore, days: Sequence[date]) -> list[Day]:
    """The scorecard as known on each day."""
    out = []
    for day in days:
        statuses = tuple(indicator_statuses(store, day))
        out.append(Day(day, build_scorecard([s.score for s in statuses]), statuses))
    return out


def without(day: Day, series_id: str) -> float | None:
    """The overall score had this indicator not been in the scorecard."""
    return build_scorecard([s.score for s in day.statuses if s.score.id != series_id]).overall


# --- the one test -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Outcome:
    horizon: int
    months: int
    apart: int  # results that do not share a month
    correlation: float | None
    hits: float  # share of months the score's sign matched the move
    rises: float  # share of months the dollar rose: always saying "up" scores this
    trend_hits: float  # share matched by the dollar's own last three months
    halves: tuple[float, float]


def _after(prices: Sequence[tuple[date, float]], day: date) -> float | None:
    i = bisect_right([d for d, _ in prices], day)
    return prices[i][1] if i < len(prices) else None


def _before(prices: Sequence[tuple[date, float]], day: date) -> float | None:
    i = bisect_right([d for d, _ in prices], day)
    return prices[i - 1][1] if i else None


def against(
    scores: Sequence[tuple[date, float]], prices: Sequence[tuple[date, float]], horizon: int
) -> Outcome | None:
    """The sign of the score on a day against the move from the first price after that day to the
    first price after the same day `horizon` months later. Nothing known later is used."""
    rows = []
    for day, score in scores:
        entry, leave = _after(prices, day), _after(prices, add_months(day, horizon))
        # The index comes out once a week, so its own trend is read a week back.
        now = _before(prices, day - timedelta(days=7))
        then = _before(prices, add_months(day, -3) - timedelta(days=7))
        if entry is None or leave is None or now is None or then is None:
            continue
        rows.append((score, 100 * (leave / entry - 1), now / then - 1))
    if len(rows) < 24:
        return None
    hit = [(s > 0) == (move > 0) for s, move, _ in rows]
    half = len(rows) // 2
    moves = [move for _, move, _ in rows]
    varied = len({s for s, _, _ in rows}) > 1 and len(set(moves)) > 1
    return Outcome(
        horizon,
        len(rows),
        len(rows) // horizon,
        statistics.correlation([s for s, _, _ in rows], moves) if varied else None,
        100 * statistics.fmean(hit),
        100 * statistics.fmean(m > 0 for m in moves),
        100 * statistics.fmean((t > 0) == (m > 0) for _, m, t in rows),
        (100 * statistics.fmean(hit[:half]), 100 * statistics.fmean(hit[half:])),
    )


def _outcome_row(o: Outcome) -> tuple[str, ...]:
    return (
        f"`TEST_DOLLAR_{o.horizon}M`",
        str(o.months),
        str(o.apart),
        "none" if o.correlation is None else f"{o.correlation:.2f}",
        f"{o.hits:.1f}%",
        f"{100 / o.apart**0.5:.1f}",
        f"{o.rises:.1f}%",
        f"{o.hits - o.rises:.1f}",
        f"{o.trend_hits:.1f}%",
        f"{o.halves[0]:.1f}%",
        f"{o.halves[1]:.1f}%",
    )


# --- the pack ---------------------------------------------------------------------------------


def _show(value: float | None, places: int = 2) -> str:
    return "none" if value is None else f"{round(value, places) + 0.0:.{places}f}"


def scorecard_pack(session: Session, today: date, start: date = START) -> str:
    store = ReplayStore(session)
    months = month_starts(start, today)
    history = replay(store, months)
    now = replay(store, [today])[0]
    back = {
        n: replay(store, [today - timedelta(days=d)])[0] for n, d in ((1, 30), (3, 91), (12, 365))
    }
    last_checked = add_months((today - COMPLETE).replace(day=1), 0)
    bias = bias_backtest(
        session, start, last_checked, store, {d.on: list(d.statuses) for d in history}
    )
    prices = [(v.period, v.value) for v in store.as_of(DOLLAR_INDEX) if v.value is not None]
    scored = [(d.on, d.card.overall) for d in history if d.card.overall is not None]
    tests = [o for h in HORIZONS if (o := against(scored, prices, h))]

    def score(day: Day, name: str) -> float | None:
        return day.card.overall if name == "overall" else day.card.pillars[name].score

    def sure(name: str) -> float:
        card = now.card
        return card.overall_confidence if name == "overall" else card.pillars[name].confidence

    names = ("overall", *PILLARS)
    out = [
        "# Quant pack: the US scorecard",
        "",
        f"Built {today.isoformat()} from the QuFin database. Scorecard version "
        f"{SCORECARD_VERSION}, catalog version {catalog_version(session)}. "
        "**Private:** it shows weights (rule 20).",
        "",
        "Scores run from -3 to +3. Every past score is worked out from what had been published on "
        "that day, with the data's own vintages. The recipe is today's, also for past dates: it "
        "was written knowing how those years went, so a past score is not a forecast made then.",
        "",
        "## The score now, and as it was known before",
        "",
        *table(
            ("Pillar", "Series", "Now", "Confidence", "1 month ago", "3 months ago", "1 year ago"),
            (
                (
                    name.capitalize(),
                    f"`SCORE_US_{name.upper()}`",
                    _show(score(now, name)),
                    _show(sure(name)),
                    *(_show(score(back[n], name)) for n in (1, 3, 12)),
                )
                for name in names
            ),
        ),
        "",
        "## Each indicator now",
        "",
        "Level is where it stands and momentum how fast it moves, both against its own ten years. "
        "Share is its part of the weight in its pillar. The last column is how far the overall "
        "score would move if the indicator were left out.",
        "",
        *table(
            (
                *("Indicator", "Series", "Pillar", "Period", "Value scored", "Score", "Level"),
                *("Momentum", "Weight", "Share", "If left out"),
            ),
            (_indicator_row(now, s) for s in now.statuses),
        ),
        "",
        "## The overall score since the start",
        "",
        *_spread(history, names),
        "",
        "## The score on the first of each of the last 24 months",
        "",
        *table(
            ("Date", "Series", "Overall", *(p.capitalize() for p in PILLARS), "Confidence"),
            (
                (
                    d.on.isoformat(),
                    "`SCORE_US_OVERALL`",
                    *(_show(score(d, n)) for n in names),
                    _show(d.card.overall_confidence),
                )
                for d in history[-24:]
            ),
        ),
        "",
        "## How many indicators had a score",
        "",
        *table(
            ("Date", "Series", "Scored", "In the scorecard"),
            (
                (
                    d.on.isoformat(),
                    "`SCORE_US_COUNT`",
                    str(sum(s.score.score is not None for s in d.statuses)),
                    str(len(d.statuses)),
                )
                for d in history
                if d.on.month == 1
            ),
        ),
        "",
        "## Bias gate (S7)",
        "",
        f"What users would have seen on the first of each month, against the same months with "
        f"complete data, {bias.start.isoformat()} to {bias.end.isoformat()}. "
        "The mean difference must stay "
        f"within ±{MAX_MEAN_BIAS}. Result: **{'PASSED' if bias.passed else 'FAILED'}**. It proves "
        "that late data does not tilt the score. It does not prove that the score predicts "
        "anything.",
        "",
        *table(
            ("Pillar", "Series", "Months", "Mean difference", "Limit", "Mean size"),
            (
                (
                    p.pillar.capitalize(),
                    f"`BIAS_{p.pillar.upper()}`",
                    str(p.observations),
                    f"{p.mean_difference:.3f}",
                    f"±{MAX_MEAN_BIAS}",
                    f"{p.mean_abs_difference:.3f}",
                )
                for p in bias.pillars
            ),
        ),
        "",
        "## Does the score say where the dollar goes?",
        "",
        f"One fixed test: is the overall score above zero before the broad dollar index "
        f"(`{DOLLAR_INDEX}`) rises? The price is the first one after the day of the score. Before "
        "costs. A hit rate means little unless it is further from 50% than the margin (about two "
        "standard errors, on results that share no month) and beats both "
        "baselines. The lead over “always up” has a margin of its own, of a similar size: a "
        "smaller lead can be chance.",
        "",
        *(
            table(
                (
                    *("Series", "Months", "Not overlapping", "Correlation", "Hit rate"),
                    *("Margin, points", "Always up", "Lead over always up", "Dollar's own trend"),
                    *("Hit rate, first half", "Hit rate, second half"),
                ),
                map(_outcome_row, tests),
            )
            if tests
            else ["Too little history to test."]
        ),
        "",
        "## What this pack cannot show",
        "",
        "- Only the United States is scored, so no pair can be scored from both sides (S8).",
        "- No strategy with costs, walk-forward test or model comparison has been run, which "
        "docs/model-validation-standard.md asks for before any claim of accuracy.",
        "- The weights are a judgement, not estimated from data.",
        "- The dollar index is read as it stands today, revisions included.",
    ]
    return "\n".join(out) + "\n"


def _indicator_row(now: Day, s: IndicatorStatus) -> tuple[str, ...]:
    i, whole = (
        s.score,
        sum(x.score.weight for x in now.statuses if x.score.pillar == s.score.pillar),
    )
    other = without(now, i.id)
    overall = now.card.overall
    moved = None if other is None or overall is None else other - overall
    return (
        s.title,
        f"`{i.id}`",
        i.pillar,
        i.period.isoformat() if i.period else "none",
        "none" if i.value is None else number(round(i.value, 3)),
        _show(i.score),
        _show(i.level_score),
        _show(i.momentum_score),
        _show(i.weight),
        f"{100 * i.weight / whole:.0f}%" if whole else "0%",
        _show(moved, 3),
    )


def _spread(history: Sequence[Day], names: Sequence[str]) -> list[str]:
    rows = []
    for name in names:
        found = [
            (v, d.on)
            for d in history
            if (v := d.card.overall if name == "overall" else d.card.pillars[name].score)
            is not None
        ]
        if not found:
            continue
        values = [v for v, _ in found]
        low, high = min(found), max(found)
        rows.append(
            (
                name.capitalize(),
                f"`SCORE_US_{name.upper()}`",
                str(len(values)),
                _show(statistics.fmean(values)),
                _show(statistics.pstdev(values)),
                f"{_show(low[0])} ({low[1].isoformat()})",
                f"{_show(high[0])} ({high[1].isoformat()})",
            )
        )
    return table(("Pillar", "Series", "Months", "Mean", "Spread", "Lowest", "Highest"), rows)
