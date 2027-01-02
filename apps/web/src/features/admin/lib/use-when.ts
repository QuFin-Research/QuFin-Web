'use client';

import { useTimezoneMode } from '@/hooks/use-timezone-mode';
import { formatWhen } from './timetable';

/** `formatWhen` in the zone the reader has chosen. */
export function useWhen() {
  const { tzMode } = useTimezoneMode();
  return (iso: string, exact = true) => formatWhen(iso, exact, new Date(), tzMode);
}
