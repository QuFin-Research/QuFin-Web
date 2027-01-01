import { queryOptions } from '@tanstack/react-query';
import { getReleases } from './service';
import type { CalendarWindow } from './types';

export const calendarQueries = {
  all: () => ['calendar'] as const,
  releases: (window: CalendarWindow) =>
    queryOptions({
      queryKey: [...calendarQueries.all(), 'releases', window] as const,
      queryFn: () => getReleases(window),
      // The live feed brings the figures; this only picks up changes of schedule.
      refetchInterval: 5 * 60_000
    })
};
