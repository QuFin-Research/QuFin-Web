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
    started_at: datetime | None = None
    finished_at: datetime | None = None
    # Requests sent, by supplier; None: not recorded (before 29 Dec 2026, or stopped half way).
    requests: dict[str, int] | None = None
    # New and revised figures the run has had from this supplier by the end of this step.
    figures: int | None = None
    series_ids: list[str] = Field(default_factory=list)  # what it asked for; empty: not recorded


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


class RunCounts(ApiModel):
    """What a run, or one supplier in it, asked. None: not recorded."""

    requests: int | None = None
    different: int | None = None
    failed_requests: int | None = None
    retries: int | None = None  # requests whose same ask had already failed in the run


class RunSummary(RunCounts):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    id: str
    trigger: Literal["scheduler", "button"]
    requested_by: str
    status: JobStatus
    started_at: datetime
    finished_at: datetime | None
    seconds: float | None
    suppliers: list[str]
    series: int
    figures: int | None  # new and revised; None: not counted (before 1 Jan 2027)
    steps: int
    failed_steps: int


class RunSupplier(RunCounts):
    source: str
    series: int
    status: str
    detail: str
    p50_ms: int | None
    p95_ms: int | None


class RunAsk(ApiModel):
    at: datetime
    source: str
    what: str
    status: int  # 0: no answer
    ms: int | None
    attempt: int


class RunSeries(ApiModel):
    """One series a run asked for, as QuFin holds it now."""

    source: str
    series_id: str
    title: str
    latest_period: date | None
    latest_value: float | None
    figures: int  # new and revised in this run


class RunFigure(ApiModel):
    source: str
    series_id: str
    period: date
    before: float | None  # None: a new period
    value: float | None


class RunDetail(ApiModel):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    run: RunSummary
    suppliers: list[RunSupplier]
    asks: list[RunAsk]
    asks_left_out: int
    series: list[RunSeries]  # empty: which series were asked was not recorded
    figures: list[RunFigure]
    figures_left_out: int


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


class AskTier(ApiModel):
    """How often a due series is asked, until `until_hours` after it was first asked."""

    until_hours: float | None  # None: from then on
    every_minutes: float


class RefreshPolicy(ApiModel):
    """The timetable's numbers, read from the constants and settings the refresh itself uses."""

    look_every_minutes: float
    release_every_minutes: float  # at a known release minute
    release_for_minutes: float
    tiers: list[AskTier]
    overdue_every_hours: float
    overdue_at: datetime  # the next daily moment for overdue series
    retry_waits_seconds: list[int]
    retry_jitter_pct: int
    button_wait_seconds: int
    step_timeout_seconds: int


class StagingState(ApiModel):
    """The candidate sources: measured, never served. Each is asked once a day."""

    candidates: int
    loaded_today: int
    to_ask: int  # neither loaded nor asked yet today
    not_loaded: dict[str, int]  # by supplier


SourceState = Literal["ready", "blocked", "paused", "no_key", "no_command"]
ContactOutcome = Literal["contacted", "not_contacted", "skipped", "unknown"]


class SourceTimetable(ApiModel):
    """One supplier: when it is asked next and when it was really contacted."""

    source: str
    series: int
    state: SourceState
    state_reason: str
    next_ask_at: datetime | None  # None: no date known, or never asked automatically
    next_ask_exact: bool  # False: only the day is known
    at_next_look: int  # series the scheduler will ask for at its next look
    next_days: list[int]  # series whose next ask falls on each UTC day, from today
    overdue: int
    held: int  # discontinued or under review: only the button asks for them
    last_contact_at: datetime | None  # by a refresh, within the runs read
    last_contact_exact: bool  # False: the run's start, from before steps kept their own times
    last_contact_requests: int | None
    last_loaded_at: datetime | None  # by any load, a refresh or by hand
    limit: str  # QuFin's ceiling for this supplier, across every program
    asked_day: int  # requests sent to it in the last 24 hours
    release_every_minutes: float  # the pace at its release minute
    resting_until: datetime | None  # it failed or asked to wait; nobody asks before this


class RunSource(ApiModel):
    source: str
    outcome: ContactOutcome
    series: int
    requests: int | None
    detail: str


class RunContacts(ApiModel):
    """A run and what it did with each supplier; one it does not list had nothing due."""

    id: str
    started_at: datetime
    finished_at: datetime | None
    requested_by: str
    status: JobStatus
    sources: list[RunSource]


class RefreshTimetable(ApiModel):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    generated_at: datetime
    today: date  # the first of `next_days`
    state: Literal["running", "waiting", "late", "never"]
    last_look_at: datetime | None
    next_look_at: datetime | None
    # The running scheduler started before the series list changed: it does not ask for new series.
    scheduler_outdated: bool
    policy: RefreshPolicy
    sources: list[SourceTimetable]
    staging: StagingState
    runs: list[RunContacts]  # newest first
    runs_read_since: datetime | None  # how far back `last_contact_at` looks


class ScheduledCheck(ApiModel):
    """One series or trial source: when it is asked next, why, and its next release."""

    series_id: str
    title: str
    country: str
    source: str
    staged: bool  # on trial: compared, never served
    serves: str  # a trial source: the series it is compared with, "" when it fills a gap
    frequency: str
    last_period: date | None
    # release: at the publisher's minute. scheduled: on the day it is expected. retry: due, not
    # published yet. overdue: past its grace. daily: a trial source's daily check. held: never
    # automatically. stopped: the supplier is blocked, has no key or no command.
    why: Literal["release", "scheduled", "retry", "overdue", "daily", "held", "stopped"]
    why_detail: str
    next_check_at: datetime | None  # a known day starts at 00:00 UTC
    release_period: date | None  # the period the next release is for
    release_at: datetime | None  # the publisher's own hour, where it is recorded
    release_date: date | None  # the day, the publisher's own or an estimate
    release_estimated: bool  # no publisher gave the day: it comes from the usual lag
    release_note: str | None = None  # why no day is shown (`app/data/schedule_status.py`)
    last_asked_at: datetime | None  # by the refresh
    last_loaded_at: datetime | None


class RefreshChecks(ApiModel):
    data: DataOrigin = Field(default="live", description=ORIGIN_DESCRIPTION)
    generated_at: datetime
    checks: list[ScheduledCheck]  # the next one first; those never asked automatically last


class RefreshRequest(ApiModel):
    """Empty on purpose: a JSON body is required, so a cross-site form cannot start a run."""
