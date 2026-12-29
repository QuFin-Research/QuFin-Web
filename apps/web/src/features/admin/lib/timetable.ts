import type { RefreshPolicy, RefreshTimetable, RunContacts, RunSource } from '../api/types';

const DAY = 86_400_000;

/** 15 → "15 min", 60 → "1 hour", 180 → "3 hours". */
export function formatWait(minutes: number): string {
  if (minutes < 1) return `${Math.round(minutes * 60)} s`;
  if (minutes < 60) return `${Math.round(minutes)} min`;
  const hours = Math.round((minutes / 60) * 10) / 10;
  return `${hours} hour${hours === 1 ? '' : 's'}`;
}

/** A moment on the reader's own clock, or, where only the UTC day is known, that day. */
export function formatWhen(iso: string, exact = true, now: Date = new Date()): string {
  const at = new Date(iso);
  const timeZone = exact ? undefined : 'UTC';
  const key = (d: Date) => d.toLocaleDateString('en-CA', { timeZone });
  const time = exact
    ? ` ${at.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}`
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

export function nextLookLine(t: RefreshTimetable, now: Date = new Date()): string {
  if (t.state === 'running') return 'A refresh is running now.';
  if (t.state === 'never') return 'The automatic refresh has never run.';
  if (t.state === 'late' || !t.nextLookAt) return 'The automatic refresh has stopped looking.';
  const minutes = Math.round((new Date(t.nextLookAt).getTime() - now.getTime()) / 60_000);
  const wait = minutes < 1 ? 'any moment now' : `in ${minutes} min`;
  return `Next automatic look ${wait} (${formatWhen(t.nextLookAt, true, now)}).`;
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
export function mechanism(p: RefreshPolicy): { title: string; text: string }[] {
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
      text: `Every ${formatWait(p.lookEveryMinutes)} on the clock, and at each known release minute, QuFin checks its own database for what is due. The look itself contacts nobody.`
    },
    {
      title: 'It asks only for what is due',
      text: 'A supplier is contacted only when one of its series has a release due or is overdue. The rest are left alone. Sources on trial (staging) are asked apart from this.'
    },
    {
      title: 'At a known release time',
      text: `It waits for the exact minute, then asks every ${formatWait(p.releaseEveryMinutes)} for ${formatWait(p.releaseForMinutes)}.`
    },
    {
      title: 'When only the day is known',
      text: 'It starts on the day the publisher or the usual delay gives, from 00:00 UTC.'
    },
    {
      title: 'Due, but not published yet',
      text: `It asks ${tiers.join(', ')}, always on the clock, so that series are asked together. A day after an early date, or once overdue, it asks every ${formatWait(p.overdueEveryHours * 60)}: next ${formatWhen(p.overdueAt)}.`
    },
    {
      title: 'If a supplier fails or refuses',
      text: `It tries again after ${waits}, each varied by up to ${p.retryJitterPct}%. A supplier that refuses is blocked until you clear it.`
    },
    {
      title: 'The Run refresh button',
      text: `It contacts the suppliers too, and skips the waits: it asks for everything due, overdue or under review. ${
        p.buttonWaitSeconds > 0
          ? `It opens ${formatWait(p.buttonWaitSeconds / 60)} after the last run started.`
          : 'It can be pressed again at once.'
      }`
    }
  ];
}
