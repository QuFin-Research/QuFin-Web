import type { CalendarEvent } from '../api/types';

export type TzMode = 'local' | 'utc';

/** Returns Monday 00:00:00 UTC of the week containing `date`. */
export function startOfWeekMonday(date: Date): Date {
  const copy = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()));
  const day = copy.getUTCDay(); // 0=Sun..6=Sat
  const diff = day === 0 ? -6 : 1 - day;
  copy.setUTCDate(copy.getUTCDate() + diff);
  return copy;
}

export function addDaysUtc(date: Date, days: number): Date {
  const copy = new Date(date.getTime());
  copy.setUTCDate(copy.getUTCDate() + days);
  return copy;
}

/** Formats a Date as YYYY-MM-DD in UTC. */
export function toDateKeyUtc(date: Date): string {
  const y = date.getUTCFullYear();
  const m = String(date.getUTCMonth() + 1).padStart(2, '0');
  const d = String(date.getUTCDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

/** Returns YYYY-MM-DD for an ISO timestamp in either browser local TZ or UTC. */
export function getEventDateKey(iso: string, mode: TzMode): string {
  const d = new Date(iso);
  if (mode === 'utc') return toDateKeyUtc(d);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

/** Parses YYYY-MM-DD into a UTC Date at noon to avoid DST edge cases when formatting day names. */
export function parseDateKey(dateKey: string): Date {
  const [y, m, d] = dateKey.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d, 12, 0, 0));
}

/**
 * Shortens verbose FRED/IMF/SNB indicator names for compact table scanning while keeping
 * the full official publisher title in the hover tooltip and right-side Release Inspector.
 */
export function formatShortIndicator(raw: string, countryName?: string | null): string {
  const cleaned = raw.trim();
  if (!cleaned) return cleaned;

  // High-frequency verbose series overrides
  const lower = cleaned.toLowerCase();
  if (lower.includes('assets: total assets') && lower.includes('less eliminations')) {
    return 'Fed Balance Sheet (Total Assets)';
  }
  if (lower.includes('3-month money market debt register claims')) {
    return '3M Money Market Claims';
  }
  if (lower.includes('spot interest rate on swiss confederation bonds, 10 years')) {
    return '10Y Bond Yield';
  }
  if (lower.includes('spot interest rate on swiss confederation bonds, 2 years')) {
    return '2Y Bond Yield';
  }
  if (lower.includes('residential property price index')) {
    return 'Residential Property Prices';
  }
  if (lower.includes('reserves excluding gold')) {
    return 'Reserves ex-Gold';
  }

  let s = cleaned;
  // Strip repeated colon prefixes (e.g. "Assets: Total Assets: ...")
  if (s.includes(':')) {
    const parts = s
      .split(':')
      .map((x) => x.trim())
      .filter(Boolean);
    // Only a prefix the title says again is dropped: "CPI: All items" keeps both.
    const repeats = (x: string) => x.toLowerCase().includes(parts[0].toLowerCase());
    s = parts.length >= 2 && parts.slice(1).some(repeats) ? parts[parts.length - 1] : s;
  }
  // Strip redundant trailing "for <Country>" / "in <Country>"
  if (countryName) {
    const escaped = countryName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    s = s.replace(new RegExp(`\\s+(?:for|in|of)\\s+(?:the\\s+)?${escaped}$`, 'i'), '');
  }
  // Keep case-sensitive check only for known country suffixes so phrases like 'for goods' stay intact
  // Strip noisy statistical qualifier suffixes
  s = s
    .replace(
      /,\s*(?:not seasonally adjusted|seasonally adjusted|monthly average|month-end|national|annual rate|preliminary|estimate)\b/gi,
      ''
    )
    .replace(/\s*\(GDP\)/i, '')
    .replace(/\bGross Domestic Product\b/i, 'GDP')
    .replace(/\bConsumer Price Index\b/i, 'CPI')
    .replace(/\bProducer Price Index\b/i, 'PPI')
    .replace(/\bPurchasing Managers'? Index\b/i, 'PMI')
    .replace(/\bSwiss Confederation\s+/i, '')
    .replace(/\s{2,}/g, ' ')
    .replace(/[,:;\s-]+$/, '')
    .trim();

  // Final hard length cap so rows never stretch into paragraphs
  return s.length > 48 ? `${s.slice(0, 45).trimEnd()}…` : s;
}

export function formatWeekRange(weekStart: Date): string {
  const weekEnd = addDaysUtc(weekStart, 6);
  const startMonth = weekStart.toLocaleDateString('en-US', { month: 'short', timeZone: 'UTC' });
  const endMonth = weekEnd.toLocaleDateString('en-US', { month: 'short', timeZone: 'UTC' });
  const startDay = weekStart.getUTCDate();
  const endDay = weekEnd.getUTCDate();
  const endYear = weekEnd.getUTCFullYear();
  if (startMonth === endMonth) {
    return `${startMonth} ${startDay} — ${endDay}, ${endYear}`;
  }
  return `${startMonth} ${startDay} — ${endMonth} ${endDay}, ${endYear}`;
}

export function formatDayChip(date: Date): { weekday: string; day: number } {
  return {
    weekday: date.toLocaleDateString('en-US', { weekday: 'short', timeZone: 'UTC' }),
    day: date.getUTCDate()
  };
}

export function formatDayHeader(dateKey: string): string {
  const d = parseDateKey(dateKey);
  return d.toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    timeZone: 'UTC'
  });
}

export function formatClockTime(iso: string, mode: TzMode): string {
  const d = new Date(iso);
  return d.toLocaleTimeString('en-US', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: mode === 'utc' ? 'UTC' : undefined
  });
}

export function formatFullDateTime(iso: string, mode: TzMode): string {
  const d = new Date(iso);
  const datePart = d.toLocaleDateString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    timeZone: mode === 'utc' ? 'UTC' : undefined
  });
  const timePart = formatClockTime(iso, mode);
  return `${datePart} · ${timePart} ${mode === 'utc' ? 'UTC' : 'local'}`;
}

export function formatOffsetLabel(date: Date, mode: TzMode): string {
  if (mode === 'utc') return 'UTC';
  const offsetMin = -date.getTimezoneOffset();
  const sign = offsetMin >= 0 ? '+' : '-';
  const abs = Math.abs(offsetMin);
  const hh = String(Math.floor(abs / 60)).padStart(2, '0');
  const mm = String(abs % 60).padStart(2, '0');
  return `UTC${sign}${hh}:${mm}`;
}

function escapeIcsText(value: string): string {
  return value
    .replaceAll('\\', '\\\\')
    .replaceAll(';', '\\;')
    .replaceAll(',', '\\,')
    .replaceAll('\n', '\\n');
}

function toIcsUtc(iso: string): string {
  const d = new Date(iso);
  return d
    .toISOString()
    .replace(/[-:]/g, '')
    .replace(/\.\d{3}/, '');
}

/** Builds an RFC 5545 .ics calendar file string for a single economic release. */
export function buildReleaseIcs(event: CalendarEvent): string {
  const start = new Date(event.scheduledUtc);
  const end = new Date(start.getTime() + 30 * 60 * 1000);
  const details = [
    `Country: ${event.country} (${event.currency})`,
    `Series ID: ${event.seriesId}`,
    `Publisher: ${event.publisher}`,
    `Period: ${event.period}`,
    `Previous: ${event.previous}`,
    event.consensus ? `Consensus: ${event.consensus}` : null,
    event.actual ? `Actual: ${event.actual}` : null,
    event.cachedBrief ? `Note: ${event.cachedBrief}` : null
  ]
    .filter(Boolean)
    .join('\n');

  return [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//QuFin Research//Economic Calendar//EN',
    'CALSCALE:GREGORIAN',
    'BEGIN:VEVENT',
    `UID:${event.id}@qufin.research`,
    `DTSTAMP:${toIcsUtc(new Date().toISOString())}`,
    // No published hour: a whole-day entry, never a made-up time.
    ...(event.timed
      ? [`DTSTART:${toIcsUtc(start.toISOString())}`, `DTEND:${toIcsUtc(end.toISOString())}`]
      : [`DTSTART;VALUE=DATE:${event.dayKey.replaceAll('-', '')}`]),
    `SUMMARY:${escapeIcsText(`${event.currency} · ${event.indicator}`)}`,
    `DESCRIPTION:${escapeIcsText(details)}`,
    'END:VEVENT',
    'END:VCALENDAR'
  ].join('\r\n');
}

/** Triggers a safe client-side .ics download without opening popups. */
export function downloadReleaseIcs(event: CalendarEvent): void {
  const content = buildReleaseIcs(event);
  const blob = new Blob([content], { type: 'text/calendar;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${event.id}.ics`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
