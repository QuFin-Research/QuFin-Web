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
