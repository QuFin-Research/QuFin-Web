import type { CheckReason, ScheduledCheck } from '../api/types';

const DAY = 86_400_000;

export const REASON: Record<CheckReason, { label: string; text: string }> = {
  release: { label: 'Release time', text: 'Asked at the minute the publisher releases it.' },
  scheduled: { label: 'Expected day', text: 'Asked from the day its release is expected.' },
  retry: { label: 'Due now', text: 'Due, but not published yet: asked again.' },
  overdue: { label: 'Overdue', text: 'Later than it has ever been: asked once a day.' },
  daily: { label: 'Staging check', text: 'A source on trial: asked once a day.' },
  held: { label: 'Held', text: 'Stopped or under review: only the button asks for it.' },
  stopped: { label: 'Not asked', text: 'The supplier cannot be asked.' }
};

/** When the check really happens: what is already due waits for the next look. */
export function checkTime(check: ScheduledCheck, nextLook: string | null): string | null {
  if (!check.nextCheckAt || !nextLook) return check.nextCheckAt;
  return new Date(check.nextCheckAt) <= new Date(nextLook) ? nextLook : check.nextCheckAt;
}

export type Slot = { at: string; series: ScheduledCheck[]; staged: ScheduledCheck[] };

/** The coming checks, grouped by the moment they happen, within `days`. */
export function comingSlots(
  checks: ScheduledCheck[],
  nextLook: string | null,
  now: Date = new Date(),
  days = 7
): Slot[] {
  const slots = new Map<number, Slot>();
  for (const check of checks) {
    const at = checkTime(check, nextLook);
    if (!at) continue;
    const time = new Date(at).getTime();
    if (time > now.getTime() + days * DAY) continue;
    const slot = slots.get(time) ?? { at, series: [], staged: [] };
    (check.staged ? slot.staged : slot.series).push(check);
    slots.set(time, slot);
  }
  return [...slots].toSorted((a, b) => a[0] - b[0]).map(([, slot]) => slot);
}

/** "in 12 min", "in 3 h", "in 5 days". */
export function countdown(iso: string, now: Date = new Date()): string {
  const minutes = Math.round((new Date(iso).getTime() - now.getTime()) / 60_000);
  if (minutes < 1) return 'now';
  if (minutes < 60) return `in ${minutes} min`;
  if (minutes < 48 * 60) {
    const rest = minutes % 60;
    return `in ${Math.floor(minutes / 60)} h${rest ? ` ${rest} min` : ''}`;
  }
  return `in ${Math.round(minutes / 1440)} days`;
}

/** 2026-10-01 → "Oct 2026", "Q4 2026" or "2026"; a week keeps its day. */
export function periodLabel(period: string, frequency: string): string {
  const at = new Date(`${period}T00:00:00Z`);
  const year = at.getUTCFullYear();
  if (/^annual/i.test(frequency)) return `${year}`;
  if (/^quarter/i.test(frequency)) return `Q${Math.floor(at.getUTCMonth() / 3) + 1} ${year}`;
  return at.toLocaleDateString('en-GB', {
    timeZone: 'UTC',
    day: /^month/i.test(frequency) ? undefined : 'numeric',
    month: 'short',
    year: 'numeric'
  });
}

export type Kind = 'all' | CheckReason;

export function filterChecks(
  checks: ScheduledCheck[],
  { q, source, kind }: { q: string; source: string; kind: Kind }
): ScheduledCheck[] {
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  return checks.filter((c) => {
    if (source !== 'all' && c.source !== source) return false;
    if (kind !== 'all' && c.why !== kind) return false;
    const text = `${c.seriesId} ${c.title} ${c.country} ${c.source}`.toLowerCase();
    return words.every((w) => text.includes(w));
  });
}
