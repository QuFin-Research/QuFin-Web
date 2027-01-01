export type CoverageHeadline = {
  countries: number;
  countriesWithGaps: number;
  /** Cells of the indicators that can exist for every country. */
  applicable: number;
  have: number;
  /** Stored but overdue, or declared and not loaded. */
  unusable: number;
  /** Not collected at all. */
  gap: number;
  /** Nobody publishes these pairs, so they are not a gap. */
  notPublished: number;
  coveragePct: number;
  /** Covered pairs tagged "License" (publisher permission pending) */
  licencePending: number;
  /** Coverage if only data with no open licence were shown */
  licensedCoveragePct: number;
};

export type Timing = 'leading' | 'coincident' | 'lagging';

export type IndicatorGap = {
  concept: string;
  indicator: string;
  timing: Timing;
  /** GROWTH, INFLATION, LABOR … */
  topic: string;
  have: number;
  unusable: number;
  gap: number;
};

/** A country and what it lacks (`concept` keys): what is in no list is held and usable. */
export type CountryGap = {
  iso3: string;
  country: string;
  /** Home of one of the 20 main currencies. */
  main: boolean;
  have: number;
  unusable: number;
  gap: number;
  missing: string[];
  /** Stored but overdue, or declared and not loaded. */
  late: string[];
  notPublished: string[];
};

/** A held series that stands in for an indicator without being the same measure. */
export type ProxySeries = {
  iso3: string;
  country: string;
  indicator: string;
  /** The indicator it stands in for; empty for a close proxy that is its own indicator. */
  standsFor: string;
  seriesId: string;
  quality: 'CLOSE_PROXY' | 'WEAK_PROXY';
  reason: string;
};

/** A held series whose history is shorter than it could be, and why. */
export type HistoryLimit = {
  iso3: string;
  country: string;
  indicator: string;
  seriesId: string;
  firstPeriod: string;
  lastPeriod: string;
  reason: string;
  /** Why it is short is not known yet. */
  reasonOpen: boolean;
  openDecision: string;
};

/** A supplier's health record (rule 37). */
export type SourceHealthRow = {
  source: string;
  owner: string;
  consecutiveFailures: number;
  breakerTripped: boolean;
  blockedReason: string;
  lastSuccess: string | null;
  releaseCheck: string;
  series: number;
  late: number;
};

/** Left out of every score: past its release, stopped or under review. */
export type LateSeries = {
  seriesId: string;
  source: string;
  country: string;
  indicator: string;
  status: 'overdue' | 'discontinued' | 'review';
  lastPeriod: string;
  reason: string;
};

export type CoverageSummary = {
  data: 'live';
  generatedAt: string;
  headline: CoverageHeadline;
  globalIndicators: number;
  byIndicator: IndicatorGap[];
  byCountry: CountryGap[];
  proxies: ProxySeries[];
  historyLimits: HistoryLimit[];
  sourceHealth: SourceHealthRow[];
  lateSeries: LateSeries[];
};

export type StepStatus =
  | 'pending'
  | 'running'
  | 'ok'
  | 'overdue'
  | 'failed'
  | 'degraded'
  | 'skipped';

export type JobStep = {
  command: string;
  source: string;
  series: number;
  status: StepStatus;
  detail: string;
  startedAt: string | null;
  finishedAt: string | null;
  /** Requests sent, by supplier; null when it was not recorded. */
  requests: Record<string, number> | null;
};

export type JobStatus = 'running' | 'succeeded' | 'failed' | 'interrupted';

export type JobRun = {
  data: 'live';
  id: string;
  job: string;
  status: JobStatus;
  requestedBy: string;
  startedAt: string;
  finishedAt: string | null;
  steps: JobStep[];
  error: string | null;
};

export type RunCounts = {
  /** null: not recorded for this run. */
  requests: number | null;
  different: number | null;
  failedRequests: number | null;
  /** Requests whose same ask had already failed in the run. */
  retries: number | null;
};

export type RunSummary = RunCounts & {
  data: 'live';
  id: string;
  trigger: 'scheduler' | 'button';
  requestedBy: string;
  status: JobStatus;
  startedAt: string;
  finishedAt: string | null;
  seconds: number | null;
  suppliers: string[];
  series: number;
  /** New and revised figures. Null: not counted. */
  figures: number | null;
  steps: number;
  failedSteps: number;
};

export type RunSupplier = RunCounts & {
  source: string;
  series: number;
  status: string;
  detail: string;
  p50Ms: number | null;
  p95Ms: number | null;
};

export type RunAsk = {
  at: string;
  source: string;
  what: string;
  /** 0: no answer. */
  status: number;
  ms: number | null;
  attempt: number;
};

export type RunSeries = {
  source: string;
  seriesId: string;
  title: string;
  latestPeriod: string | null;
  latestValue: number | null;
  /** New and revised in this run. */
  figures: number;
};

export type RunFigure = {
  source: string;
  seriesId: string;
  period: string;
  /** Null: a new period. */
  before: number | null;
  value: number | null;
};

export type RunDetail = {
  run: RunSummary;
  suppliers: RunSupplier[];
  asks: RunAsk[];
  asksLeftOut: number;
  /** Empty: which series were asked was not recorded. */
  series: RunSeries[];
  figures: RunFigure[];
  figuresLeftOut: number;
};

export type ScorecardState = 'updated' | 'partial' | 'stale';

export type ScorecardStatus = {
  state: ScorecardState;
  reason: string;
  latestPeriod: string | null;
  scoredSeries: number;
  usableSeries: number;
  overdueSeries: string[];
  dataLoadedAt: string | null;
};

/** Something in the running of QuFin that needs an admin now, worst first. */
export type OpsAlert = { level: 'error' | 'warning'; title: string; detail: string };

export type AdminStatus = {
  data: 'live';
  scorecard: ScorecardStatus;
  coverage: CoverageHeadline;
  lastRun: JobRun | null;
  running: boolean;
  nextRefreshAllowedAt: string | null;
  alerts: OpsAlert[];
};

/** The numbers the refresh itself runs on; the page writes none of its own. */
export type RefreshPolicy = {
  lookEveryMinutes: number;
  /** At a known release minute. */
  releaseEveryMinutes: number;
  releaseForMinutes: number;
  /** How often a due series is asked, until so many hours after it was first asked. */
  tiers: { untilHours: number | null; everyMinutes: number }[];
  overdueEveryHours: number;
  /** The next daily moment for overdue series. */
  overdueAt: string;
  retryWaitsSeconds: number[];
  retryJitterPct: number;
  buttonWaitSeconds: number;
  stepTimeoutSeconds: number;
};

export type SourceTimetable = {
  limit: string;
  askedDay: number;
  releaseEveryMinutes: number;
  restingUntil: string | null;
  source: string;
  series: number;
  state: 'ready' | 'paused' | 'blocked' | 'no_key' | 'no_command';
  stateReason: string;
  nextAskAt: string | null;
  /** False: only the (UTC) day is known. */
  nextAskExact: boolean;
  atNextLook: number;
  /** Series whose next ask falls on each UTC day, from `today`. */
  nextDays: number[];
  overdue: number;
  held: number;
  lastContactAt: string | null;
  lastContactExact: boolean;
  lastContactRequests: number | null;
  lastLoadedAt: string | null;
};

export type ContactOutcome = 'contacted' | 'not_contacted' | 'skipped' | 'unknown';

export type RunSource = {
  source: string;
  outcome: ContactOutcome;
  series: number;
  requests: number | null;
  detail: string;
};

export type RunContacts = {
  id: string;
  startedAt: string;
  finishedAt: string | null;
  requestedBy: string;
  status: JobStatus;
  sources: RunSource[];
};

export type RefreshTimetable = {
  data: 'live';
  generatedAt: string;
  today: string;
  state: 'running' | 'waiting' | 'late' | 'never';
  lastLookAt: string | null;
  nextLookAt: string | null;
  /** The running scheduler started before the series list changed. */
  schedulerOutdated: boolean;
  policy: RefreshPolicy;
  sources: SourceTimetable[];
  staging: {
    candidates: number;
    loadedToday: number;
    /** Neither loaded nor asked yet today. */
    toAsk: number;
    notLoaded: Record<string, number>;
  };
  runs: RunContacts[];
  runsReadSince: string | null;
};

export type CheckReason =
  | 'release'
  | 'scheduled'
  | 'retry'
  | 'overdue'
  | 'daily'
  | 'held'
  | 'stopped';

/** One series, or one source on trial: when it is asked next, why, and its next release. */
export type ScheduledCheck = {
  seriesId: string;
  title: string;
  country: string;
  source: string;
  /** On trial: compared with the series it `serves`, never shown as data. */
  staged: boolean;
  serves: string;
  frequency: string;
  lastPeriod: string | null;
  why: CheckReason;
  whyDetail: string;
  nextCheckAt: string | null;
  releasePeriod: string | null;
  /** The publisher's own hour, where it is recorded. */
  releaseAt: string | null;
  /** The day, the publisher's own or an estimate. */
  releaseDate: string | null;
  /** No publisher gave the day: it comes from the usual lag. */
  releaseEstimated: boolean;
  releaseNote: string | null;
  lastAskedAt: string | null;
  lastLoadedAt: string | null;
};

export type RefreshChecks = { data: 'live'; generatedAt: string; checks: ScheduledCheck[] };
