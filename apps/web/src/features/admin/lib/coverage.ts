import type {
  CountryGap,
  CoverageSummary,
  HistoryLimit,
  IndicatorGap,
  ProxySeries,
  Timing
} from '../api/types';

export type CellState = 'held' | 'late' | 'missing' | 'not-published';

/** One indicator of one country. */
export type Cell = { country: CountryGap; indicator: IndicatorGap; state: CellState };

export type Scope = 'all' | 'main';
export type CellFilter = { scope: Scope; timing: Timing | 'all'; topic: string; search: string };
export type Tally = { held: number; late: number; missing: number };

export const TIMINGS: Timing[] = ['leading', 'coincident', 'lagging'];
export const TIMING_LABEL: Record<Timing, string> = {
  leading: 'Leading',
  coincident: 'Coincident',
  lagging: 'Lagging'
};
export const TIMING_NOTE: Record<Timing, string> = {
  leading: 'turn before the economy',
  coincident: 'move with it',
  lagging: 'confirm after'
};

const TOPIC_LABEL: Record<string, string> = {
  GROWTH: 'Growth',
  INFLATION: 'Inflation',
  LABOR: 'Labour',
  MONETARY: 'Money and rates',
  SURVEYS: 'Surveys',
  CONSUMPTION: 'Consumption',
  TRADE: 'Trade and external',
  FISCAL: 'Public finance',
  ENERGY: 'Energy',
  MARKETS: 'Markets',
  HOUSING: 'Housing'
};
export const topicLabel = (topic: string) => TOPIC_LABEL[topic] ?? topic;

/** Every country against every indicator, rebuilt from the short lists the API sends. */
export function buildCells(coverage: Pick<CoverageSummary, 'byCountry' | 'byIndicator'>): Cell[] {
  return coverage.byCountry.flatMap((country) => {
    const states = new Map<string, CellState>([
      ...country.missing.map((c) => [c, 'missing'] as const),
      ...country.late.map((c) => [c, 'late'] as const),
      ...country.notPublished.map((c) => [c, 'not-published'] as const)
    ]);
    return coverage.byIndicator.map((indicator) => ({
      country,
      indicator,
      state: states.get(indicator.concept) ?? 'held'
    }));
  });
}

export function filterCells(cells: Cell[], filter: CellFilter): Cell[] {
  const wanted = filter.search.trim().toLowerCase();
  return cells.filter(
    ({ country, indicator }) =>
      (filter.scope === 'all' || country.main) &&
      (filter.timing === 'all' || indicator.timing === filter.timing) &&
      (filter.topic === 'all' || indicator.topic === filter.topic) &&
      (!wanted ||
        country.country.toLowerCase().includes(wanted) ||
        indicator.indicator.toLowerCase().includes(wanted))
  );
}

export function tally(cells: Cell[]): Tally {
  const count: Tally = { held: 0, late: 0, missing: 0 };
  for (const { state } of cells) if (state !== 'not-published') count[state] += 1;
  return count;
}

export function groupBy<T>(items: T[], key: (item: T) => string): Map<string, T[]> {
  const groups = new Map<string, T[]>();
  for (const item of items) {
    const group = groups.get(key(item));
    if (group) group.push(item);
    else groups.set(key(item), [item]);
  }
  return groups;
}

/** 0 to 100, whole; pairs nobody publishes are not in the tally. */
export function heldShare({ held, late, missing }: Tally): number {
  const total = held + late + missing;
  return total === 0 ? 0 : Math.round((100 * held) / total);
}

export type ToCollect = { indicator: IndicatorGap; main: string[]; all: number };

/**
 * What to collect next: the indicators the main economies lack most, then those the most
 * countries lack. `main` names the main economies without it.
 */
export function collectNext(cells: Cell[], timing: Timing | 'all', limit: number): ToCollect[] {
  const missing = cells.filter(
    (c) => c.state === 'missing' && (timing === 'all' || c.indicator.timing === timing)
  );
  return [...groupBy(missing, (c) => c.indicator.concept).values()]
    .map((group) => ({
      indicator: group[0]!.indicator,
      main: group.filter((c) => c.country.main).map((c) => c.country.country),
      all: group.length
    }))
    .toSorted(
      (a, b) =>
        b.main.length - a.main.length ||
        b.all - a.all ||
        a.indicator.indicator.localeCompare(b.indicator.indicator)
    )
    .slice(0, limit);
}

/** Years between 1990, where every history should start, and the first year held. */
export const yearsShort = (firstPeriod: string) =>
  firstPeriod ? Math.max(0, Number(firstPeriod.slice(0, 4)) - 1990) : 0;

/** Gaps filled by a series QuFin already held for a narrower indicator: no new data. */
export const closedByCloseMatch = (proxies: ProxySeries[], iso3s: Set<string>) =>
  proxies.filter((p) => p.quality === 'CLOSE_PROXY' && p.standsFor && iso3s.has(p.iso3)).length;

export type NotesGroup<T> = { iso3: string; country: string; rows: T[] };

/** One group per country, the largest first, for the lists that open country by country. */
export function byCountry<T extends HistoryLimit | ProxySeries>(rows: T[]): NotesGroup<T>[] {
  return [...groupBy(rows, (r) => r.iso3)]
    .map(([iso3, group]) => ({ iso3, country: group[0]!.country, rows: group }))
    .toSorted((a, b) => b.rows.length - a.rows.length || a.country.localeCompare(b.country));
}
