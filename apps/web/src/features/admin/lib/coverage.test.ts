import { describe, expect, it } from 'vitest';
import type { CountryGap, HistoryLimit, IndicatorGap, ProxySeries, Timing } from '../api/types';
import {
  buildCells,
  byCountry,
  closedByCloseMatch,
  collectNext,
  filterCells,
  heldShare,
  tally,
  yearsShort
} from './coverage';

const indicator = (concept: string, timing: Timing, topic = 'GROWTH'): IndicatorGap => ({
  concept,
  indicator: concept.toUpperCase(),
  timing,
  topic,
  have: 0,
  unusable: 0,
  gap: 0
});
const country = (iso3: string, main: boolean, over: Partial<CountryGap> = {}): CountryGap => ({
  iso3,
  country: iso3,
  main,
  have: 0,
  unusable: 0,
  gap: 0,
  missing: [],
  late: [],
  notPublished: [],
  ...over
});
const cells = buildCells({
  byIndicator: [
    indicator('orders', 'leading'),
    indicator('gdp', 'coincident'),
    indicator('cpi', 'lagging', 'INFLATION')
  ],
  byCountry: [
    country('JPN', true, { missing: ['orders'], late: ['cpi'] }),
    country('KEN', false, { missing: ['orders', 'gdp'], notPublished: ['cpi'] }),
    country('PER', false, { missing: ['gdp'] })
  ]
});
const ALL = { scope: 'all', timing: 'all', topic: 'all', search: '' } as const;

describe('coverage cells', () => {
  it('counts what is in no list as held and leaves out what nobody publishes', () => {
    expect(cells).toHaveLength(9);
    expect(tally(cells)).toEqual({ held: 3, late: 1, missing: 4 });
    expect(heldShare(tally(cells))).toBe(38);
    expect(heldShare({ held: 0, late: 0, missing: 0 })).toBe(0);
  });

  it('filters by economy, timing, topic and text', () => {
    expect(tally(filterCells(cells, { ...ALL, scope: 'main' })).missing).toBe(1);
    expect(tally(filterCells(cells, { ...ALL, timing: 'leading' })).missing).toBe(2);
    expect(tally(filterCells(cells, { ...ALL, topic: 'INFLATION' })).late).toBe(1);
    expect(filterCells(cells, { ...ALL, search: ' ken ' })).toHaveLength(3);
    expect(filterCells(cells, { ...ALL, search: 'gdp' })).toHaveLength(3);
  });

  it('puts what the main economies lack before what many small ones lack', () => {
    const next = collectNext(cells, 'all', 5);
    expect(next.map((n) => [n.indicator.concept, n.main, n.all])).toEqual([
      ['orders', ['JPN'], 2],
      ['gdp', [], 2]
    ]);
    expect(collectNext(cells, 'coincident', 5)).toHaveLength(1);
  });
});

const proxy = (iso3: string, quality: ProxySeries['quality'], standsFor: string) =>
  ({ iso3, quality, standsFor }) as ProxySeries;

describe('close matches', () => {
  it('counts only close matches that fill another indicator, in the economies shown', () => {
    const rows = [
      proxy('CAN', 'CLOSE_PROXY', 'PPI'),
      proxy('CAN', 'CLOSE_PROXY', ''),
      proxy('CAN', 'WEAK_PROXY', 'PPI'),
      proxy('POL', 'CLOSE_PROXY', 'PPI')
    ];
    expect(closedByCloseMatch(rows, new Set(['CAN', 'POL']))).toBe(2);
    expect(closedByCloseMatch(rows, new Set(['CAN']))).toBe(1);
  });
});

describe('history notes', () => {
  it('counts the years after 1990 and groups by country, largest first', () => {
    expect(yearsShort('2012-01-01')).toBe(22);
    expect(yearsShort('1980-01-01')).toBe(0);
    expect(yearsShort('')).toBe(0);
    const rows = ['PER', 'JPN', 'JPN'].map((iso3) => ({ iso3, country: iso3 }) as HistoryLimit);
    expect(byCountry(rows).map((g) => [g.iso3, g.rows.length])).toEqual([
      ['JPN', 2],
      ['PER', 1]
    ]);
  });
});
