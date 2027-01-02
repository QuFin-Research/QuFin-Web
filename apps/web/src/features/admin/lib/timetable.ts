import type { TzMode } from '@/features/calendar/lib/calendar-utils';
import type { RefreshPolicy, RefreshTimetable, RunContacts, RunSource } from '../api/types';

const DAY = 86_400_000;

/** 15 → "15 min", 60 → "1 hour", 180 → "3 hours". */
export function formatWait(minutes: number): string {
  if (minutes < 1) return `${Math.round(minutes * 60)} s`;
  if (minutes < 60) return `${Math.round(minutes)} min`;
  const hours = Math.round((minutes / 60) * 10) / 10;
  return `${hours} hour${hours === 1 ? '' : 's'}`;
}

/** A moment on the reader's clock or in UTC, or, where only the UTC day is known, that day. */
export function formatWhen(
  iso: string,
  exact = true,
  now: Date = new Date(),
  tzMode: TzMode = 'local'
): string {
  const at = new Date(iso);
  const timeZone = exact && tzMode === 'local' ? undefined : 'UTC';
  const key = (d: Date) => d.toLocaleDateString('en-CA', { timeZone });
  const clock = { timeZone, hour: '2-digit', minute: '2-digit' } as const;
  const time = exact
    ? ` ${at.toLocaleTimeString('en-GB', clock)}${tzMode === 'utc' ? ' UTC' : ''}`
    : '';
  if (key(at) === key(now)) return `Today${time}`;
  if (key(at) === key(new Date(now.getTime() + DAY))) return `Tomorrow${time}`;
  if (key(at) === key(new Date(now.getTime() - DAY))) return `Yesterday${time}`;
  const far = Math.abs(at.getTime() - now.getTime()) > 300 * DAY;
  const day = at.toLocaleDateString('en-GB', {
    timeZone,
    day: 'numeric',
    month: 'short',
    ...(far ? { year: 'numeric' } : { weekday: 'short' })
  });
  return `${day}${time}`;
}

/** The seven UTC days the counts of `nextDays` belong to. */
export function dayLabels(today: string): string[] {
  const start = new Date(`${today}T00:00:00Z`).getTime();
  return Array.from({ length: 7 }, (_, i) =>
    i === 0
      ? 'Today'
      : new Date(start + i * DAY).toLocaleDateString('en-GB', {
          timeZone: 'UTC',
          weekday: 'short',
          day: 'numeric'
        })
  );
}

export function nextLookLine(
  t: RefreshTimetable,
  now: Date = new Date(),
  tzMode: TzMode = 'local'
): string {
  if (t.state === 'running') return 'A refresh is running now.';
  if (t.state === 'never') return 'The automatic refresh has never run.';
  if (t.state === 'late' || !t.nextLookAt) return 'The automatic refresh has stopped looking.';
  const minutes = Math.round((new Date(t.nextLookAt).getTime() - now.getTime()) / 60_000);
  const wait = minutes < 1 ? 'any moment now' : `in ${minutes} min`;
  return `Next automatic look ${wait} (${formatWhen(t.nextLookAt, true, now, tzMode)}).`;
}

export const isStaging = (s: RunSource) => s.source === 'staging';

/** What a run did, in one sentence. Suppliers it does not list had nothing due. */
export function runLine(run: RunContacts, suppliers: number): string {
  const served = run.sources.filter((s) => !isStaging(s));
  const contacted = served.filter((s) => s.outcome === 'contacted').length;
  const idle = Math.max(0, suppliers - served.length);
  const staging = run.sources.some((s) => isStaging(s) && s.outcome === 'contacted');
  return (
    `contacted ${contacted} of ${suppliers} suppliers; ${idle} had nothing due` +
    (staging ? '; staging also asked its trial sources' : '')
  );
}

export function lastRunLine(t: RefreshTimetable): string {
  const run = t.runs[0];
  if (!run || run.status === 'running') return '';
  const asked = run.sources.filter((s) => !isStaging(s) && s.outcome === 'contacted').length;
  return `The last run contacted ${asked} of ${t.sources.length} suppliers.`;
}

/** The mechanism in plain sentences; every number comes from the API. */
export function mechanism(
  p: RefreshPolicy,
  paces: number[] = [p.releaseEveryMinutes]
): { title: string; text: string }[] {
  const [fastest, slowest] = [Math.min(...paces), Math.max(...paces)];
  const pace =
    fastest === slowest
      ? formatWait(fastest)
      : `${formatWait(fastest)} to ${formatWait(slowest)}, as each supplier's limits allow,`;
  const tiers = p.tiers.map((t, i) => {
    const every = `every ${formatWait(t.everyMinutes)}`;
    if (t.untilHours === null) return `then ${every}`;
    return i === 0
      ? `${every} for ${formatWait(t.untilHours * 60)}`
      : `${every} until ${formatWait(t.untilHours * 60)}`;
  });
  const waits = p.retryWaitsSeconds.map((s) => formatWait(s / 60)).join(', ');
  return [
    {
      title: 'It looks often',
      text: `QuFin reads its own database for what is due every ${formatWait(p.lookEveryMinutes)} on the clock, at each known release minute, and every few minutes just after one. A look contacts nobody and is not a run: a run starts only when something is due, one for each supplier.`
    },
    {
      title: 'It asks only for what is due',
      text: 'The refresh asks for a series when its release has arrived, when it is overdue, and ahead of a release day that is only an estimate. Apart from this, sources on trial (staging) are asked, and the daily check reads a thirtieth of the recorded series at their sources.'
    },
    {
      title: 'At a known release time',
      text: `Nothing is asked before the minute. Then it asks every ${pace} for ${formatWait(p.releaseForMinutes)}.`
    },
    {
      title: 'When only the day is known',
      text: "A confirmed day with no hour is asked from 00:00 UTC. A day that is only an estimate is also looked at once a day from 7 days before it, once the period has ended (not for the OECD), and on the day at the publisher's usual hour."
    },
    {
      title: 'Due, but not published yet',
      text: `It asks ${tiers.join(', ')}, always on the clock, so that series are asked together. Once overdue, or after a day of asking ahead of the usual delay, it asks every ${formatWait(p.overdueEveryHours * 60)}: next ${formatWhen(p.overdueAt)}.`
    },
    {
      title: 'If a supplier fails or refuses',
      text: `It tries again after ${waits}, each varied by up to ${p.retryJitterPct}%. A supplier that refuses is blocked until you clear it.`
    },
    {
      title: 'The Run refresh button',
      text: `It skips the waits and asks at once for every series whose release has arrived, is overdue or is under review. A blocked or paused supplier is still left alone. ${
        p.buttonWaitSeconds > 0
          ? `It opens ${formatWait(p.buttonWaitSeconds / 60)} after the last press; the background refresh does not count.`
          : 'It can be pressed again at once.'
      }`
    }
  ];
}
