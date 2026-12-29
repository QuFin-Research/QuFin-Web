import type { SeriesDisclaimer } from '../api/types';

export const DISCLAIMER_LABEL: Record<SeriesDisclaimer['kind'], string> = {
  missing: 'Missing periods',
  calculated: 'Calculated by QuFin',
  merged: 'Merged data',
  break: 'Break in the series',
  match: 'Not an exact match',
  history: 'History'
};

/** The hover text of the badge: one line per disclaimer. */
export function disclaimerTooltip(disclaimers: SeriesDisclaimer[]): string {
  return disclaimers.map((d) => `${DISCLAIMER_LABEL[d.kind]}: ${d.text}`).join('\n');
}
