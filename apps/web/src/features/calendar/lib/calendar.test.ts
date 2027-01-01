import { describe, expect, it } from 'vitest';
import type { CalendarEvent, CalendarRelease, LiveFigure } from '../api/types';
import { delayText, localDay, releaseTime, withFigure } from './calendar';

const event = (seriesId: string): CalendarEvent => ({
  seriesId,
  title: seriesId,
  units: 'Percent',
  country: 'USA',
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
