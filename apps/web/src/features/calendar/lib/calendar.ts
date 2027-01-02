import { periodLabel } from '@/features/admin/lib/checks';
import type { ApiEvent, CalendarRelease, LiveFigure } from '../api/types';

const pad = (n: number) => String(n).padStart(2, '0');

/** A day as YYYY-MM-DD on the viewer's own calendar, `days` from `now`. */
export function localDay(now: Date, days = 0) {
  const day = new Date(now.getFullYear(), now.getMonth(), now.getDate() + days);
  return `${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}`;
}

/** The releases with one newly arrived figure put in. A later revision leaves the first print. */
export function withFigure(releases: CalendarRelease[], figure: LiveFigure) {
  let changed = false;
  const next = releases.map((release) => {
    const at = release.events.findIndex(
      (e) =>
        e.seriesId === figure.seriesId && e.period === figure.period && e.status === 'scheduled'
    );
    if (at < 0 || figure.value === null) return release;
    changed = true;
    const events = release.events.with(at, {
      ...release.events[at],
      status: 'released',
      actualValue: figure.value,
      firstObservedAt: figure.firstObservedAt,
      delaySeconds: figure.delaySeconds
    });
    const done = events.every((e) => e.status === 'released');
    return { ...release, events, status: done ? ('released' as const) : release.status };
  });
  return changed ? next : releases;
}

/** Whether a release has a day to be listed under: without one, only the reason is shown. */
export const hasDay = (release: Pick<CalendarRelease, 'scheduleStatus'>) =>
  release.scheduleStatus === 'confirmed' || release.scheduleStatus === 'estimated';

/** The day it is at `now` in `zone`, or on the viewer's own calendar. */
export const dayIn = (now: Date, zone?: string) =>
  zone ? new Intl.DateTimeFormat('en-CA', { timeZone: zone }).format(now) : localDay(now);

/** Whether a release is past its time, or its day where no hour is given, and not all out. */
export function isLate(
  release: Pick<CalendarRelease, 'status' | 'scheduleStatus' | 'releaseAt' | 'localDate'>,
  now: Date,
  zone?: string
) {
  if (release.status === 'released' || !hasDay(release)) return false;
  if (release.releaseAt) return now > new Date(release.releaseAt);
  return release.localDate < dayIn(now, zone);
}

/** The months or quarters a release's figures are for. */
export const periods = (events: Pick<ApiEvent, 'period' | 'frequency'>[]) =>
  [...new Set(events.map((e) => periodLabel(e.period, e.frequency)))].join(', ');

/** The time on the viewer's clock, or on `zone`'s, or why there is none. */
export function releaseTime(
  release: Pick<CalendarRelease, 'releaseAt' | 'estimated'>,
  zone?: string
) {
  if (release.estimated) return 'Date estimated';
  if (!release.releaseAt) return 'Time not published';
  return new Date(release.releaseAt).toLocaleTimeString(undefined, {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: zone
  });
}

export function delayText(seconds: number | null) {
  if (seconds === null) return '';
  if (seconds < 120) return `${seconds} s after release`;
  if (seconds < 7200) return `${Math.round(seconds / 60)} min after release`;
  return `${Math.round(seconds / 3600)} h after release`;
}

export const valueText = (value: number | null) =>
  value === null ? '—' : value.toLocaleString(undefined, { maximumFractionDigits: 2 });
