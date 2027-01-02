'use client';

import { useQuery } from '@tanstack/react-query';
import { Badge } from '@/components/ui/badge';
import { marketQueries } from '@/features/market/api/queries';
import { cn } from '@/lib/utils';

/** Where a number comes from. "sample": generated for development, not market data. */
export type DataOrigin = 'live' | 'sample';

export const SAMPLE_DATA_NOTE =
  'Sample data generated for development: not market data and not a trading signal.';

/** Overall origin of a set of values: live only when every one of them is live. */
export function originOf(items: { data?: DataOrigin }[] | undefined): DataOrigin {
  return items?.length && items.every((i) => i.data === 'live') ? 'live' : 'sample';
}

/**
 * Marks a card or value as sample data, signed in or not. Driven by the origin the API
 * reports, so it disappears only when that data is live; a missing origin counts as sample.
 */
export function SampleDataBadge({
  origin,
  className
}: {
  origin: DataOrigin | undefined;
  className?: string;
}) {
  if (origin === 'live') return null;
  return (
    <Badge variant='destructive' title={SAMPLE_DATA_NOTE} className={cn('shrink-0', className)}>
      Sample data
    </Badge>
  );
}

export const SAMPLE_WARNING = 'Prices and signals are sample data. Do not trade on them.';

/** Which screens are sample and which are live, in full. */
export const SAMPLE_SCOPE =
  'Prices, charts, signals, hit rates, drivers, backtests and decision tests are generated for ' +
  'development; they are not market data and not trading signals. Live data: Macro data, ' +
  'Calendar, Compare countries, Comparison studio, Positioning and the US macro scorecard.';

/** Whether prices and signals are still sample data: also while that is loading or unknown. */
export function useSamplePrices() {
  const { data: snapshots } = useQuery(marketQueries.snapshots());
  return originOf(snapshots) !== 'live';
}
