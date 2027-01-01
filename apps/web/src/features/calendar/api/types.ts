// Mirrors services/api/app/schemas/taxonomy.py (the fields the calendar page uses).

export type CalendarEvent = {
  seriesId: string;
  title: string;
  units: string;
  country: string | null;
  period: string;
  frequency: string;
  status: 'released' | 'scheduled';
  previousValue: number | null;
  actualValue: number | null;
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
  events: CalendarEvent[];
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
