import { describe, expect, it } from 'vitest';
import type { RunSummary } from '../api/types';
import { formatTook, sortRuns } from './run-log';

describe('run log', () => {
  it('says how long a run took', () => {
    expect([null, 45, 365, 7800].map(formatTook)).toEqual(['–', '45 s', '6 min 5 s', '2 h 10 min']);
  });

  it('puts the longest run first and a running one last', () => {
    const runs = [10, null, 300].map((seconds, i) => ({ id: String(i), seconds }) as RunSummary);
    expect(sortRuns(runs, 'longest').map((r) => r.id)).toEqual(['2', '0', '1']);
    expect(sortRuns(runs, 'newest')).toBe(runs);
  });
});
