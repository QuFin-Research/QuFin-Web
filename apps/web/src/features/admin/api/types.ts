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
  coveragePct: number;
  /** Covered pairs tagged "License" (publisher permission pending) */
  licencePending: number;
  /** Coverage if only data with no open licence were shown */
  licensedCoveragePct: number;
};

export type IndicatorGap = {
  concept: string;
  indicator: string;
  have: number;
  unusable: number;
  gap: number;
};

export type CountryGap = {
  iso3: string;
  country: string;
  have: number;
  unusable: number;
  gap: number;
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
  overdueSeries: string[];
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
