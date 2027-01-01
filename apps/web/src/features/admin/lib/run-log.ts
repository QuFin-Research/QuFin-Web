import type { RunSummary } from '../api/types';

/** A run's length in words: "45 s", "6 min 5 s", "2 h 10 min". Still running: a dash. */
export function formatTook(seconds: number | null): string {
  if (seconds === null) return '–';
  const s = Math.round(seconds);
  if (s < 60) return `${s} s`;
  if (s < 3600) return `${Math.floor(s / 60)} min ${s % 60} s`;
  return `${Math.floor(s / 3600)} h ${Math.floor((s % 3600) / 60)} min`;
}

/** Newest first as the API sends them, or longest first with running runs last. */
export function sortRuns(runs: RunSummary[], order: 'newest' | 'longest'): RunSummary[] {
  if (order === 'newest') return runs;
  return runs.toSorted((a, b) => (b.seconds ?? -1) - (a.seconds ?? -1));
}
