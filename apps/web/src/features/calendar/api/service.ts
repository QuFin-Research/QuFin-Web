// ============================================================
// Calendar Service — releases by day, and the live feed
// ============================================================
//   GET /v1/macro/calendar/releases?from&to&tz
//   GET /v1/macro/calendar/stream      (server-sent events, one `figure` per new figure)
// ============================================================

import { apiClient, apiUrl } from '@/lib/api-client';
import { periodLabel } from '@/features/admin/lib/checks';
import { listAssets } from '@/features/market/api/service';
import { hasDay, isLate, valueText } from '../lib/calendar';
import { resolveCountryMeta } from '../lib/countries';
import type { CalendarEvent, CalendarRelease, CalendarWindow } from './types';

export const calendarAvailable = apiUrl !== undefined;

export const getReleases = ({ from, to, tz }: CalendarWindow) =>
  apiClient<CalendarRelease[]>(
    `/v1/macro/calendar/releases?${new URLSearchParams({ from, to, tz })}`
  );

export const streamUrl = () => `${apiUrl}/v1/macro/calendar/stream`;

/** Each live figure as one calendar line. What the API does not supply stays null. */
export function toCalendarEvents(
  releases: CalendarRelease[],
  now: Date,
  zone: string
): CalendarEvent[] {
  const pairs = listAssets().filter((asset) => asset.assetClass === 'FX');
  return releases.flatMap((release) =>
    release.events.map((e) => {
      const day = hasDay(release) ? release.localDate : '';
      const at = release.estimated ? null : release.releaseAt;
      const late = isLate({ ...release, status: 'scheduled' }, now, zone);
      const country = resolveCountryMeta(e.country);
      return {
        id: `${e.seriesId}-${e.period}`,
        data: 'live' as const,
        scheduledUtc: at ?? `${release.localDate}T00:00:00Z`,
        timed: at !== null,
        estimated: release.estimated,
        dayKey: day,
        scheduleNote: release.scheduleNote,
        knownAtUtc: e.firstObservedAt,
        countryCode: e.country ?? undefined,
        currency: e.currency ?? '',
        country: country?.name ?? e.country ?? '',
        indicator: e.title,
        seriesId: e.seriesId,
        publisher: release.publisher ?? '',
        period: periodLabel(e.period, e.frequency),
        impact: null,
        timingClass: e.cycle,
        status: e.status === 'released' ? 'live' : late ? 'delayed' : 'expected',
        unit: e.units,
        previous: valueText(e.previousValue),
        consensus: e.consensusEstimate === null ? null : valueText(e.consensusEstimate),
        actual: e.actualValue === null ? null : valueText(e.actualValue),
        surpriseSigma: e.surpriseScore,
        pitQuality: null,
        redistributionAllowed: null,
        cachedBrief: null,
        pairs: e.currency
          ? pairs.filter((a) => a.symbol.includes(e.currency as string)).map((a) => a.symbol)
          : []
      };
    })
  );
}
