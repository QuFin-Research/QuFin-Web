import { describe, expect, it } from 'vitest';
import type { ApiEvent, CalendarRelease, LiveFigure } from '../api/types';
import { delayText, isLate, localDay, releaseTime, withFigure } from './calendar';
import { toCalendarEvents } from '../api/service';
import { buildReleaseIcs, formatShortIndicator } from './calendar-utils';

const event = (seriesId: string): ApiEvent => ({
  seriesId,
  title: seriesId,
  units: 'Percent',
  country: 'USA',
  currency: 'USD',
  consensusEstimate: null,
  surpriseScore: null,
  timeSource: null,
  cycle: null,
  period: '2026-12-01',
  frequency: 'Monthly',
  status: 'scheduled',
  previousValue: 4.1,
  actualValue: null,
  firstObservedAt: null,
  delaySeconds: null
});

const release: CalendarRelease = {
  publisher: 'BLS',
  releaseName: 'Employment Situation',
  releaseDate: '2027-01-08',
  estimated: false,
  scheduleStatus: 'confirmed',
  scheduleNote: null,
  localDate: '2027-01-08',
  releaseAt: '2027-01-08T13:30:00Z',
  status: 'scheduled',
  countries: ['USA'],
  indicators: 2,
  events: [event('UNRATE'), event('PAYEMS')]
};

const figure: LiveFigure = {
  id: 1,
  seriesId: 'UNRATE',
  period: '2026-12-01',
  value: 4.2,
  firstObservedAt: '2027-01-08T13:30:40Z',
  delaySeconds: 40
};

describe('withFigure', () => {
  it('puts the figure in its row and waits for the rest of the release', () => {
    const [first] = withFigure([release], figure);
    expect(first.events[0]).toMatchObject({ status: 'released', actualValue: 4.2 });
    expect(first.status).toBe('scheduled');
    const [both] = withFigure([first], { ...figure, id: 2, seriesId: 'PAYEMS' });
    expect(both.status).toBe('released');
  });

  it('keeps the first print and ignores what is not on the page', () => {
    const released = withFigure([release], figure);
    expect(withFigure(released, { ...figure, value: 9 })).toBe(released);
    expect(withFigure(released, { ...figure, seriesId: 'OTHER' })).toBe(released);
  });
});

describe('labels', () => {
  it('says when there is no time rather than inventing one', () => {
    expect(releaseTime({ releaseAt: '2027-01-08T13:30:00Z', estimated: true })).toBe(
      'Date estimated'
    );
    expect(releaseTime({ releaseAt: null, estimated: false })).toBe('Time not published');
  });

  it('writes the delay in words and days on the local calendar', () => {
    expect(delayText(40)).toBe('40 s after release');
    expect(delayText(2040)).toBe('34 min after release');
    expect(delayText(null)).toBe('');
    expect(localDay(new Date(2027, 0, 31, 23), 1)).toBe('2027-02-01');
  });
});

describe('isLate', () => {
  const noon = (day: string) => new Date(`${day}T12:00:00Z`);

  it('is late once its hour has passed and it is not out', () => {
    expect(isLate(release, new Date('2027-01-08T13:29:00Z'))).toBe(false);
    expect(isLate(release, new Date('2027-01-08T13:31:00Z'))).toBe(true);
    expect(isLate({ ...release, status: 'released' }, noon('2027-01-09'))).toBe(false);
  });

  it('with no hour, is late only after its day is over', () => {
    const untimed = { ...release, releaseAt: null };
    expect(isLate(untimed, noon('2027-01-08'))).toBe(false);
    expect(isLate(untimed, noon('2027-01-09'))).toBe(true);
  });

  it('is never late without a day', () => {
    const undated = { ...release, releaseAt: null, scheduleStatus: 'unavailable' as const };
    expect(isLate(undated, noon('2027-02-01'))).toBe(false);
  });
});

describe('short indicator names', () => {
  it.each([
    ['Real Gross Domestic Product (GDP) for Canada', 'Canada', 'Real GDP'],
    ['Reserves Excluding Gold for Spain', 'Spain', 'Reserves ex-Gold'],
    [
      'Swiss Confederation 3-month money market debt register claims, monthly average',
      'Switzerland',
      '3M Money Market Claims'
    ],
    [
      'Assets: Total Assets: Total Assets (Less Eliminations from Consolidation): Wednesday Level',
      'United States',
      'Fed Balance Sheet (Total Assets)'
    ],
    ['Consumer Prices: All items', 'Japan', 'Consumer Prices: All items'],
    ['Unemployment Rate', 'United States', 'Unemployment Rate']
  ])('shortens %s', (full, country, short) => {
    expect(formatShortIndicator(full, country)).toBe(short);
  });
});

describe('live rows as calendar lines', () => {
  const now = new Date('2027-01-01T00:00:00Z');

  it('makes up nothing the API does not supply', () => {
    const [line] = toCalendarEvents([release], now, 'UTC');
    expect(line).toMatchObject({
      country: 'United States',
      timed: true,
      impact: null,
      consensus: null,
      actual: null,
      pitQuality: null,
      status: 'expected'
    });
  });

  it('gives no hour where none is published', () => {
    const [line] = toCalendarEvents(
      [{ ...release, releaseAt: null, estimated: true, scheduleStatus: 'estimated' }],
      now,
      'UTC'
    );
    expect(line.timed).toBe(false);
    expect(buildReleaseIcs(line)).toContain('DTSTART;VALUE=DATE:20270108');
  });
});
