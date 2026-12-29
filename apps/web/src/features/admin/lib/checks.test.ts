import { describe, expect, it } from 'vitest';
import type { ScheduledCheck } from '../api/types';
import { checkTime, comingSlots, countdown, filterChecks, periodLabel } from './checks';

const check = (seriesId: string, nextCheckAt: string | null, more: Partial<ScheduledCheck> = {}) =>
  ({
    seriesId,
    title: `Title of ${seriesId}`,
    country: 'US',
    source: 'fred',
    staged: false,
    why: 'retry',
    nextCheckAt,
    ...more
  }) as ScheduledCheck;

const NOW = new Date('2026-12-29T20:05:00Z');
const LOOK = '2026-12-29T20:15:00Z';

describe('checks', () => {
  it('puts what is already due at the next look and leaves later checks at their own time', () => {
    expect(checkTime(check('A', '2026-12-29T20:00:00Z'), LOOK)).toBe(LOOK);
    expect(checkTime(check('A', '2026-12-29T21:00:00Z'), LOOK)).toBe('2026-12-29T21:00:00Z');
    expect(checkTime(check('A', null), LOOK)).toBeNull();
  });

  it('groups checks by moment, soonest first, with staging apart', () => {
    const slots = comingSlots(
      [
        check('LATER', '2026-12-29T21:00:00Z'),
        check('DUE', '2026-12-29T20:00:00Z'),
        check('CAND', '2026-12-29T20:05:00Z', { staged: true }),
        check('NEVER', null),
        check('FAR', '2027-02-01T00:00:00Z')
      ],
      LOOK,
      NOW
    );
    expect(slots.map((s) => [s.at, s.series.length, s.staged.length])).toEqual([
      [LOOK, 1, 1],
      ['2026-12-29T21:00:00Z', 1, 0]
    ]);
  });

  it('words the wait and the period', () => {
    expect(countdown(LOOK, NOW)).toBe('in 10 min');
    expect(countdown('2026-12-29T23:20:00Z', NOW)).toBe('in 3 h 15 min');
    expect(countdown('2027-01-05T20:05:00Z', NOW)).toBe('in 7 days');
    expect(periodLabel('2026-10-01', 'Quarterly')).toBe('Q4 2026');
    expect(periodLabel('2026-11-01', 'Monthly')).toBe('Nov 2026');
    expect(periodLabel('2025-01-01', 'Annual')).toBe('2025');
  });

  it('finds a series by any of its words, supplier and reason', () => {
    const rows = [check('A', null), check('B', null, { source: 'oecd', why: 'overdue' })];
    const all = { q: '', source: 'all', kind: 'all' } as const;
    expect(filterChecks(rows, { ...all, q: 'title oecd' })).toEqual([rows[1]]);
    expect(filterChecks(rows, { ...all, kind: 'overdue' })).toEqual([rows[1]]);
    expect(filterChecks(rows, { ...all, source: 'fred' })).toEqual([rows[0]]);
  });
});
