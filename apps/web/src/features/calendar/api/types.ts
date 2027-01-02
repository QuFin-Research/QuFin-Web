import type { DataOrigin } from '@/components/sample-data';

export type PitQuality = 'true_vintage' | 'live_captured_only' | 'revised_history_only';
export type QuarantineState = 'clear' | 'held';

// Mirrors services/api/app/schemas/taxonomy.py (the fields the calendar page uses).

export type ApiEvent = {
  seriesId: string;
  title: string;
  units: string;
  country: string | null;
  currency: string | null;
  period: string;
  frequency: string;
  status: 'released' | 'scheduled';
  previousValue: number | null;
  actualValue: number | null;
  /** Empty until a licensed consensus feed supplies them. */
  consensusEstimate: number | null;
  surpriseScore: number | null;
  timeSource: string | null;
  /** When the series tends to turn, from the indicator catalog */
  cycle: TimingClass | null;
  firstObservedAt: string | null;
  delaySeconds: number | null;
};

export type CalendarRelease = {
  publisher: string | null;
  releaseName: string | null;
  releaseDate: string;
  estimated: boolean;
  scheduleStatus: 'confirmed' | 'estimated' | 'not_scheduled' | 'unavailable';
  scheduleNote: string | null;
  localDate: string;
  releaseAt: string | null;
  status: 'released' | 'scheduled';
  countries: string[];
  indicators: number;
  events: ApiEvent[];
};

/** One figure as it arrives on the live feed. */
export type LiveFigure = {
  id: number;
  seriesId: string;
  period: string;
  value: number | null;
  firstObservedAt: string;
  delaySeconds: number | null;
};

export type CalendarWindow = { from: string; to: string; tz: string };

export type ReleaseImpact = 'high' | 'medium' | 'low';
export type ReleaseStatus = 'expected' | 'delayed' | 'live' | 'quarantined';
export type TimingClass = 'leading' | 'coincident' | 'lagging';

export type CalendarEvent = {
  id: string;
  data: DataOrigin;
  /** Scheduled UTC timestamp (ISO-8601); midnight, for sorting only, where `timed` is false */
  scheduledUtc: string;
  /** Whether the publisher's hour is known */
  timed: boolean;
  estimated: boolean;
  /** The release day as YYYY-MM-DD on the chosen clock; empty when none is published */
  dayKey: string;
  scheduleNote: string | null;
  /** Exact publication UTC timestamp once released */
  knownAtUtc: string | null;
  /** ISO 3166-1 alpha-3 code (plus EMU for Euro Area, XKX for Kosovo) across all 87 QuFin economies */
  countryCode?: string;
  /** ISO 4217 currency code (e.g. USD, EUR, CZK, PKR, ZAR, JPY, etc.) */
  currency: string;
  country: string;
  indicator: string;
  seriesId: string;
  publisher: string;
  period: string;
  impact?: ReleaseImpact | null;
  /** Cycle timing classification from QuFin's indicator registry */
  timingClass?: TimingClass | null;
  status: ReleaseStatus;
  unit: string;
  previous: string;
  consensus: string | null;
  actual: string | null;
  /** (actual - consensus) / historical std dev of surprises */
  surpriseSigma: number | null;
  pitQuality?: PitQuality | null;
  redistributionAllowed?: boolean | null;
  quarantineState?: QuarantineState;
  quarantineNote?: string | null;
  /** Affected primary instruments for quick jump links */
  pairs?: string[];
  /** One-paragraph cached post-release note grounded in the release */
  cachedBrief?: string | null;
};
