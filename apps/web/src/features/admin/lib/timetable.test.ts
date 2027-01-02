import { describe, expect, it } from 'vitest';
import type { RefreshPolicy, RefreshTimetable, RunContacts } from '../api/types';
import { dayLabels, formatWait, formatWhen, mechanism, nextLookLine, runLine } from './timetable';

const POLICY: RefreshPolicy = {
  lookEveryMinutes: 15,
  releaseEveryMinutes: 2,
  releaseForMinutes: 30,
  tiers: [
    { untilHours: 2, everyMinutes: 15 },
    { untilHours: 6, everyMinutes: 60 },
    { untilHours: null, everyMinutes: 180 }
  ],
  overdueEveryHours: 24,
  overdueAt: '2026-12-30T06:00:00Z',
  retryWaitsSeconds: [15, 60, 300, 900, 3600],
  retryJitterPct: 20,
  buttonWaitSeconds: 600,
  stepTimeoutSeconds: 1800
};

const RUN: RunContacts = {
  id: '1',
  startedAt: '2026-12-29T17:23:00Z',
  finishedAt: null,
  requestedBy: 'scheduler',
  status: 'succeeded',
  sources: [
    {
      source: 'fred',
      outcome: 'contacted',
      series: 3,
      requests: 4,
      detail: ''
    },
    {
      source: 'oecd',
      outcome: 'skipped',
      series: 1,
      requests: null,
      detail: ''
    },
    {
      source: 'staging',
      outcome: 'contacted',
      series: 0,
      requests: 9,
      detail: ''
    }
  ]
};

const TIMETABLE = {
  state: 'waiting',
  nextLookAt: '2026-12-29T17:46:00Z'
} as RefreshTimetable;
const NOW = new Date('2026-12-29T17:36:00Z');

describe('refresh timetable', () => {
  it('words waits in the unit a person would use', () => {
    expect([0.25, 2, 60, 180].map(formatWait)).toEqual(['15 s', '2 min', '1 hour', '3 hours']);
  });

  it('writes the mechanism from the numbers it is given', () => {
    const text = mechanism(POLICY)
      .map((m) => m.text)
      .join(' ');
    expect(text).toContain('every 15 min for 2 hours, every 1 hour until 6 hours, then every 3');
    expect(text).toContain('after 15 s, 1 min, 5 min, 15 min, 1 hour');
    const slower = mechanism({ ...POLICY, lookEveryMinutes: 45 });
    expect(slower[0]!.text).toContain('45 min');
  });

  it('counts staging apart and calls the unlisted suppliers idle', () => {
    expect(runLine(RUN, 40)).toBe(
      'contacted 1 of 40 suppliers; 38 had nothing due; staging also asked its trial sources'
    );
  });

  it('says when the next look is, or that there is none', () => {
    expect(nextLookLine(TIMETABLE, NOW)).toContain('in 10 min');
    expect(nextLookLine({ ...TIMETABLE, state: 'late' }, NOW)).toContain('stopped');
    expect(nextLookLine({ ...TIMETABLE, state: 'running' }, NOW)).toContain('running');
  });

  it('shows no hour where only the day is known', () => {
    expect(formatWhen('2026-12-30T00:00:00Z', false, NOW)).toBe('Tomorrow');
    expect(formatWhen('2027-01-05T00:00:00Z', false, NOW)).toBe('Tue 5 Jan');
    expect(dayLabels('2026-12-29').slice(0, 2)).toEqual(['Today', 'Wed 30']);
  });
});

describe('formatWhen in UTC', () => {
  it('names the zone, and leaves a day without an hour alone', () => {
    const now = new Date('2026-12-29T12:00:00Z');
    expect(formatWhen('2026-12-29T23:30:00Z', true, now, 'utc')).toBe('Today 23:30 UTC');
    expect(formatWhen('2026-12-29T00:00:00Z', false, now, 'utc')).toBe('Today');
  });
});
