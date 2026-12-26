"""Admin and data-scientist views: coverage, scorecard freshness and data refresh runs."""

from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.schemas.base import ORIGIN_DESCRIPTION, ApiModel, DataOrigin

JobStatus = Literal["running", "succeeded", "failed", "interrupted"]
StepStatus = Literal["pending", "running", "ok", "overdue", "failed", "degraded", "skipped"]
ScorecardState = Literal["updated", "partial", "stale"]


class IndicatorGap(ApiModel):
    """An indicator every country could have, and how many countries have it."""

    concept: str
    indicator: str
    timing: Literal["leading", "coincident", "lagging"]  # of most of its series
    topic: str  # the pillar or reference class, for example "INFLATION"
    have: int
    unusable: int  # stored but overdue, or declared and not loaded
    gap: int


class CountryGap(ApiModel):
    """A country, and the indicators it lacks (`concept` keys): what is in none of the three
    lists is held and usable."""

    iso3: str
    country: str
    main: bool  # home of one of the 20 main currencies, which QuFin works on first
    have: int
    unusable: int
    gap: int
    missing: list[str]
    late: list[str]  # stored but overdue, or declared and not loaded
    not_published: list[str]  # its producer does not publish it for this country


class ProxySeries(ApiModel):
    """A held series that stands in for an indicator without being the same measure (rule 39)."""

    iso3: str
    country: str
    indicator: str  # what the series measures
    stands_for: str  # the indicator it stands in for, "" when it is a close proxy of its own
    series_id: str
    quality: Literal["CLOSE_PROXY", "WEAK_PROXY"]
    reason: str


class HistoryLimit(ApiModel):
    """A held series whose history is shorter than it could be, and why (checked at the source)."""

    iso3: str
    country: str
    indicator: str
    series_id: str
    first_period: str
    last_period: str
    reason: str
    reason_open: bool = False  # why it is short is not known yet
    open_decision: str = ""  # the owner's declaration, while a treatment is undecided


class CoverageHeadline(ApiModel):
    """The few numbers every admin and data scientist sees at sign-in."""

    countries: int
    countries_with_gaps: int
    applicable: int  # cells of the indicators that can exist for every country
    have: int
    unusable: int
    gap: int
    not_published: int = 0  # part of `applicable`, but nobody publishes them: not a gap
    coverage_pct: float
    # Of the `have` pairs, those whose publisher has given no written permission yet (tagged
    # "License"); the rest is what could be shown today without any open licence.
    licence_pending: int = 0
    licensed_coverage_pct: float = 0


class SourceHealthRow(ApiModel):
    """A supplier's health record (rule 37)."""

    source: str
    owner: str
    consecutive_failures: int
    breaker_tripped: bool
    blocked_reason: str
    last_success: datetime | None
    release_check: str
    series: int
    late: int


class LateSeries(ApiModel):
    """A series left out of every score: past its release, stopped or under review."""

    series_id: str
    source: str
    country: str
    indicator: str
    status: Literal["overdue", "discontinued", "review"]
    last_period: str
    reason: str


class CoverageSummary(ApiModel):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    generated_at: datetime
    headline: CoverageHeadline
    global_indicators: int
    by_indicator: list[IndicatorGap]
    by_country: list[CountryGap]
    proxies: list[ProxySeries]
    history_limits: list[HistoryLimit]
    source_health: list[SourceHealthRow]
    late_series: list[LateSeries]


class JobStep(ApiModel):
    command: str
    source: str
    series: int
    status: StepStatus
    detail: str = ""


class JobRun(ApiModel):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    id: str
    job: str
    status: JobStatus
    requested_by: str
    started_at: datetime
    finished_at: datetime | None
    steps: list[JobStep]
    error: str | None


class ScorecardStatus(ApiModel):
    """Whether the scorecard is being kept up to date by the backend."""

    state: ScorecardState
    reason: str
    latest_period: date | None
    scored_series: int
    usable_series: int
    overdue_series: list[str]
    data_loaded_at: datetime | None  # the newest ingest of any series


class OpsAlert(ApiModel):
    """Something in the running of QuFin that needs an admin now."""

    level: Literal["error", "warning"]
    title: str
    detail: str


class AdminStatus(ApiModel):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    scorecard: ScorecardStatus
    coverage: CoverageHeadline
    last_run: JobRun | None
    running: bool
    next_refresh_allowed_at: datetime | None
    alerts: list[OpsAlert]  # worst first; empty when everything runs


class RefreshRequest(ApiModel):
    """Empty on purpose: a JSON body is required, so a cross-site form cannot start a run."""
