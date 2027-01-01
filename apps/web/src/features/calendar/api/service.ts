// ============================================================
// Calendar Service — releases by day, and the live feed
// ============================================================
//   GET /v1/macro/calendar/releases?from&to&tz
//   GET /v1/macro/calendar/stream      (server-sent events, one `figure` per new figure)
// ============================================================

import { apiClient, apiUrl } from '@/lib/api-client';
import type { CalendarRelease, CalendarWindow } from './types';

export const calendarAvailable = apiUrl !== undefined;

export const getReleases = ({ from, to, tz }: CalendarWindow) =>
  apiClient<CalendarRelease[]>(
    `/v1/macro/calendar/releases?${new URLSearchParams({ from, to, tz })}`
  );

export const streamUrl = () => `${apiUrl}/v1/macro/calendar/stream`;
