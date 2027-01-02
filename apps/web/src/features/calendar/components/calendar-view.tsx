'use client';

import { Fragment, useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import Link from 'next/link';
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { Icons } from '@/components/icons';
import { SampleDataBadge } from '@/components/sample-data';
import { Button } from '@/components/ui/button';
import { Calendar } from '@/components/ui/calendar';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { NativeSelect, NativeSelectOption } from '@/components/ui/native-select';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow
} from '@/components/ui/table';
import { cn } from '@/lib/utils';
import { calendarQueries } from '../api/queries';
import { calendarAvailable, streamUrl, toCalendarEvents } from '../api/service';
import type {
  CalendarEvent,
  CalendarRelease,
  LiveFigure,
  ReleaseImpact,
  ReleaseStatus,
  TimingClass
} from '../api/types';
import { localDay, withFigure } from '../lib/calendar';
import {
  addDaysUtc,
  downloadReleaseIcs,
  formatClockTime,
  formatDayChip,
  formatDayHeader,
  formatFullDateTime,
  formatOffsetLabel,
  formatShortIndicator,
  formatWeekRange,
  getEventDateKey,
  parseDateKey,
  startOfWeekMonday,
  toDateKeyUtc,
  type TzMode
} from '../lib/calendar-utils';
import {
  MAIN_ECONOMY_ISO3,
  QUFIN_COUNTRY_LIST,
  QUFIN_CURRENCIES,
  resolveCountryMeta
} from '../lib/countries';
import { CountryFlag } from './country-flag';

/** Puts each figure from the live feed into the loaded rows, without loading the page again. */
function useLiveFigures(enabled: boolean) {
  const client = useQueryClient();
  const [live, setLive] = useState(false);
  useEffect(() => {
    if (!enabled) return;
    const source = new EventSource(streamUrl());
    source.addEventListener('open', () => setLive(true));
    source.addEventListener('error', () => setLive(source.readyState !== EventSource.CLOSED));
    source.addEventListener('figure', (message) => {
      const figure = JSON.parse((message as MessageEvent<string>).data) as LiveFigure;
      client.setQueriesData<CalendarRelease[]>(
        { queryKey: calendarQueries.all() },
        (held) => held && withFigure(held, figure)
      );
    });
    return () => source.close();
  }, [client, enabled]);
  return live;
}

const never = () => () => {};

/** The viewer's day and zone, known only in the browser: the server renders without them. */
function viewerNow() {
  return `${localDay(new Date())} ${Intl.DateTimeFormat().resolvedOptions().timeZone}`;
}

/** The time now, kept to the minute, so a release turns late while the page is open. */
function useNow() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 60_000);
    return () => clearInterval(timer);
  }, []);
  return now;
}

type StatusTab = 'all' | 'expected' | 'live' | 'issues';

const STATUS_TABS: { value: StatusTab; label: string }[] = [
  { value: 'all', label: 'All releases' },
  { value: 'expected', label: 'Upcoming' },
  { value: 'live', label: 'Released' },
  { value: 'issues', label: 'Late / held' }
];

const STATUS_LABEL: Record<ReleaseStatus, string> = {
  expected: 'Due',
  delayed: 'Late',
  live: 'Out',
  quarantined: 'Held'
};

const TIMING_LABEL: Record<TimingClass, string> = {
  leading: 'Leading',
  coincident: 'Coincident',
  lagging: 'Lagging'
};

const TIMING_TEXT_CLASS: Record<TimingClass, string> = {
  leading: 'text-sky-400',
  coincident: 'text-violet-400',
  lagging: 'text-amber-400'
};

const TIMING_BADGE_CLASS: Record<TimingClass, string> = {
  leading: 'border-sky-500/40 bg-sky-500/10 text-sky-400',
  coincident: 'border-violet-500/40 bg-violet-500/10 text-violet-400',
  lagging: 'border-amber-500/40 bg-amber-500/10 text-amber-400'
};

const TIMING_TABS: { value: 'ALL' | TimingClass; label: string }[] = [
  { value: 'ALL', label: 'All' },
  { value: 'leading', label: 'Leading' },
  { value: 'coincident', label: 'Coincident' },
  { value: 'lagging', label: 'Lagging' }
];

const PIT_LABEL: Record<NonNullable<CalendarEvent['pitQuality']>, string> = {
  true_vintage: 'True vintage',
  live_captured_only: 'Live captured',
  revised_history_only: 'Revised only'
};

function ImpactDots({ impact }: { impact: ReleaseImpact }) {
  const filled = impact === 'high' ? 3 : impact === 'medium' ? 2 : 1;
  const activeColor =
    impact === 'high' ? 'bg-bear' : impact === 'medium' ? 'bg-amber-500' : 'bg-bull';
  return (
    <span
      className='inline-flex items-center gap-0.5'
      title={`${impact.charAt(0).toUpperCase()}${impact.slice(1)} impact`}
      aria-label={`${impact} impact`}
    >
      {[1, 2, 3].map((idx) => (
        <span
          key={idx}
          className={cn(
            'size-1.5 rounded-full',
            idx <= filled ? activeColor : 'bg-muted-foreground/25'
          )}
        />
      ))}
    </span>
  );
}

function handleExportIcs(event: CalendarEvent) {
  downloadReleaseIcs(event);
  toast.success(`Saved ${event.currency} ${event.indicator} (.ics)`);
}

export function CalendarView() {
  const seen = useSyncExternalStore(never, viewerNow, () => null);
  if (!calendarAvailable) {
    return <p className='text-sm'>Set NEXT_PUBLIC_API_URL to connect the calendar.</p>;
  }
  if (!seen) return <Skeleton className='h-[560px] w-full rounded-xl' />;
  const [today, tz] = seen.split(' ');
  return <Board today={today} tz={tz} />;
}

function Board({ today, tz }: { today: string; tz: string }) {
  const anchorDate = useMemo(() => new Date(`${today}T12:00:00Z`), [today]);
  const initialWeekStart = useMemo(() => startOfWeekMonday(anchorDate), [anchorDate]);

  const [tzMode, setTzMode] = useState<TzMode>('utc');
  const [weekStart, setWeekStart] = useState<Date>(initialWeekStart);
  const [showAllDates, setShowAllDates] = useState<boolean>(false);
  const [selectedDayKey, setSelectedDayKey] = useState<string | null>(null);
  const [pickerOpen, setPickerOpen] = useState(false);

  const [statusTab, setStatusTab] = useState<StatusTab>('all');
  const [scope, setScope] = useState<'main' | 'all'>('all');
  const [countryFilter, setCountryFilter] = useState<string>('ALL');
  const [currency, setCurrency] = useState<string>('ALL');
  const [timingFilter, setTimingFilter] = useState<'ALL' | TimingClass>('ALL');
  const [impact, setImpact] = useState<string>('ALL');
  const [search, setSearch] = useState('');
  const [selectedId, setSelectedId] = useState('');

  const zone = tzMode === 'utc' ? 'UTC' : tz;
  const nowClock = useNow();
  // A week with a day either side, or, for "All dates", last week to five weeks ahead.
  const from = showAllDates ? addDaysUtc(initialWeekStart, -7) : addDaysUtc(weekStart, -1);
  const to = showAllDates ? addDaysUtc(initialWeekStart, 41) : addDaysUtc(weekStart, 7);
  const live = useLiveFigures(true);
  const {
    data: releases,
    error,
    isPlaceholderData
  } = useQuery({
    ...calendarQueries.releases({ from: toDateKeyUtc(from), to: toDateKeyUtc(to), tz: zone }),
    placeholderData: keepPreviousData
  });
  const all = useMemo(
    () => toCalendarEvents(releases ?? [], nowClock, zone),
    [releases, nowClock, zone]
  );

  const todayKey = getEventDateKey(nowClock.toISOString(), tzMode);

  const weekDays = useMemo(() => {
    return Array.from({ length: 7 }, (_, i) => {
      const date = addDaysUtc(weekStart, i);
      return {
        date,
        key: toDateKeyUtc(date),
        ...formatDayChip(date)
      };
    });
  }, [weekStart]);

  const weekDayKeys = useMemo(() => new Set(weekDays.map((d) => d.key)), [weekDays]);

  // Base filter (status + currency + impact + search) used for day counts & KPIs
  const baseFiltered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return all
      .filter((e) => {
        if (statusTab === 'expected' && e.status !== 'expected') return false;
        if (statusTab === 'live' && e.status !== 'live') return false;
        if (statusTab === 'issues' && e.status !== 'delayed' && e.status !== 'quarantined') {
          return false;
        }
        const resolved = resolveCountryMeta(e.countryCode, e.currency, e.country);
        const iso3 = (e.countryCode ?? resolved?.iso3 ?? '').toUpperCase();
        if (scope === 'main' && iso3 && !MAIN_ECONOMY_ISO3.has(iso3)) return false;
        if (countryFilter !== 'ALL' && iso3 !== countryFilter) return false;
        if (currency !== 'ALL' && e.currency !== currency) return false;
        if (timingFilter !== 'ALL' && e.timingClass !== timingFilter) return false;
        if (impact !== 'ALL' && e.impact !== impact) return false;
        if (
          q &&
          !`${e.indicator} ${e.country} ${iso3} ${e.currency} ${e.seriesId} ${e.publisher}`
            .toLowerCase()
            .includes(q)
        ) {
          return false;
        }
        return true;
      })
      .toSorted((a, b) => a.scheduledUtc.localeCompare(b.scheduledUtc));
  }, [all, statusTab, scope, countryFilter, currency, timingFilter, impact, search]);

  const dayCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const ev of baseFiltered) {
      const k = ev.dayKey;
      counts.set(k, (counts.get(k) ?? 0) + 1);
    }
    return counts;
  }, [baseFiltered]);

  const scopedEvents = useMemo(() => {
    return baseFiltered.filter((ev) => {
      if (showAllDates) return true;
      const k = ev.dayKey;
      if (selectedDayKey) return k === selectedDayKey;
      return weekDayKeys.has(k);
    });
  }, [baseFiltered, showAllDates, selectedDayKey, weekDayKeys]);

  const groupedByDay = useMemo(() => {
    const map = new Map<string, CalendarEvent[]>();
    for (const ev of scopedEvents) {
      const k = ev.dayKey;
      const list = map.get(k);
      if (list) list.push(ev);
      else map.set(k, [ev]);
    }
    return Array.from(map.entries()).toSorted(([a], [b]) => a.localeCompare(b));
  }, [scopedEvents]);

  // Always show Prev., Cons., Actual, and Surprise columns (displaying — when null)
  const hasForecastData = true;

  const selected = scopedEvents.find((e) => e.id === selectedId) ?? scopedEvents[0] ?? null;

  // KPI metrics reflect the active view scope
  const kpiScope = showAllDates
    ? baseFiltered
    : baseFiltered.filter((e) => weekDayKeys.has(e.dayKey));
  const upcomingCount = kpiScope.filter((e) => e.status === 'expected').length;
  const releasedCount = kpiScope.filter((e) => e.status === 'live').length;
  const issuesCount = kpiScope.filter(
    (e) => e.status === 'delayed' || e.status === 'quarantined'
  ).length;
  const pitKnown = kpiScope.filter((e) => e.pitQuality != null);
  const trueVintagePct = pitKnown.length
    ? Math.round(
        (pitKnown.filter((e) => e.pitQuality === 'true_vintage').length / pitKnown.length) * 100
      )
    : null;

  const liveClockLabel = `${formatClockTime(nowClock.toISOString(), tzMode)} (${formatOffsetLabel(nowClock, tzMode)})`;

  const handleJumpToday = () => {
    setShowAllDates(false);
    setWeekStart(startOfWeekMonday(parseDateKey(todayKey)));
    setSelectedDayKey(null);
  };

  const handleStepWeek = (deltaWeeks: number) => {
    setShowAllDates(false);
    setSelectedDayKey(null);
    setWeekStart((prev) => addDaysUtc(prev, deltaWeeks * 7));
  };

  const handlePickDate = (picked: Date | undefined) => {
    if (!picked) return;
    const pickedUtc = new Date(Date.UTC(picked.getFullYear(), picked.getMonth(), picked.getDate()));
    setShowAllDates(false);
    setWeekStart(startOfWeekMonday(pickedUtc));
    setSelectedDayKey(toDateKeyUtc(pickedUtc));
    setPickerOpen(false);
  };

  const clearAllFilters = () => {
    setStatusTab('all');
    setScope('all');
    setCountryFilter('ALL');
    setCurrency('ALL');
    setTimingFilter('ALL');
    setImpact('ALL');
    setSearch('');
    setSelectedDayKey(null);
    setShowAllDates(true);
  };

  if (error) return <p className='text-sm'>Could not load the calendar: {error.message}</p>;
  if (!releases) return <Skeleton className='h-[560px] w-full rounded-xl' />;

  const hasImpact = all.some((e) => e.impact);
  const timeOf = (e: CalendarEvent) =>
    e.timed ? formatClockTime(e.scheduledUtc, tzMode) : e.estimated ? 'Est.' : '—';
  const scheduled = (e: CalendarEvent, mode: TzMode) =>
    e.timed
      ? formatFullDateTime(e.scheduledUtc, mode)
      : e.dayKey
        ? `${formatDayHeader(e.dayKey)} · ${e.estimated ? 'date estimated' : 'time not published'}`
        : 'No published date';

  return (
    <div className={cn('flex flex-col gap-4', isPlaceholderData && 'opacity-60')}>
      {/* Week navigator + live clock */}
      <div className='flex flex-col gap-3'>
        <div className='flex flex-wrap items-center justify-between gap-3'>
          <div className='flex flex-wrap items-center gap-2'>
            <Button variant='outline' size='sm' onClick={handleJumpToday}>
              Today
            </Button>

            <Popover open={pickerOpen} onOpenChange={setPickerOpen}>
              <PopoverTrigger
                render={
                  <Button variant='outline' size='icon-sm' aria-label='Pick a date'>
                    <Icons.calendar className='size-4' />
                  </Button>
                }
              />
              <PopoverContent className='w-auto p-0' align='start'>
                <Calendar
                  mode='single'
                  selected={selectedDayKey ? parseDateKey(selectedDayKey) : weekStart}
                  onSelect={handlePickDate}
                />
              </PopoverContent>
            </Popover>

            <div className='border-border bg-background inline-flex items-center rounded-md border'>
              <Button
                variant='ghost'
                size='icon-sm'
                onClick={() => handleStepWeek(-1)}
                aria-label='Previous week'
                className='rounded-r-none'
              >
                <Icons.chevronLeft className='size-4' />
              </Button>
              <Button
                variant='ghost'
                size='icon-sm'
                onClick={() => handleStepWeek(1)}
                aria-label='Next week'
                className='rounded-l-none border-l'
              >
                <Icons.chevronRight className='size-4' />
              </Button>
            </div>

            <span className='px-1 text-sm font-semibold tracking-tight'>
              {showAllDates
                ? `${formatDayHeader(toDateKeyUtc(from))} to ${formatDayHeader(toDateKeyUtc(to))}`
                : formatWeekRange(weekStart)}
            </span>

            <Button
              variant={showAllDates ? 'secondary' : 'ghost'}
              size='sm'
              onClick={() => {
                setShowAllDates((v) => !v);
                setSelectedDayKey(null);
              }}
              className='text-xs'
            >
              {showAllDates ? `Back to week (${baseFiltered.length} shown)` : 'All dates'}
            </Button>
          </div>

          <div className='flex flex-wrap items-center gap-2.5'>
            <div className='text-muted-foreground inline-flex items-center gap-2 text-xs'>
              <span
                className={cn(
                  'inline-block size-1.5 rounded-full',
                  live ? 'bg-bull' : 'bg-muted-foreground'
                )}
                aria-hidden='true'
              />
              <span>{live ? 'Live' : 'Not connected'}</span>
              <span aria-hidden='true'>·</span>
              <Icons.clock className='size-3.5' />
              <span className='font-mono tabular-nums'>{liveClockLabel}</span>
            </div>
            <div className='bg-muted inline-flex items-center gap-0.5 rounded-md p-0.5'>
              {(['local', 'utc'] as const).map((mode) => (
                <button
                  key={mode}
                  type='button'
                  onClick={() => setTzMode(mode)}
                  className={cn(
                    'rounded px-2.5 py-1 text-[11px] font-medium uppercase transition-colors',
                    tzMode === mode
                      ? 'bg-background text-foreground shadow-xs'
                      : 'text-muted-foreground hover:text-foreground'
                  )}
                >
                  {mode}
                </button>
              ))}
            </div>
            <SampleDataBadge origin='live' />
          </div>
        </div>

        {/* Interactive 7-day jump strip */}
        <div className='flex items-center gap-1.5 overflow-x-auto pb-1'>
          <button
            type='button'
            onClick={() => {
              setShowAllDates(false);
              setSelectedDayKey(null);
            }}
            className={cn(
              'shrink-0 rounded-md border px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors',
              !showAllDates && selectedDayKey === null
                ? 'border-primary bg-primary text-primary-foreground'
                : 'border-border bg-card text-muted-foreground hover:text-foreground'
            )}
          >
            All week
          </button>

          {weekDays.map((day) => {
            const count = dayCounts.get(day.key) ?? 0;
            const isToday = day.key === todayKey;
            const isSelected = !showAllDates && selectedDayKey === day.key;
            return (
              <button
                key={day.key}
                type='button'
                onClick={() => {
                  setShowAllDates(false);
                  setSelectedDayKey((prev) => (prev === day.key ? null : day.key));
                }}
                className={cn(
                  'inline-flex shrink-0 items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors',
                  isSelected
                    ? 'border-primary bg-primary text-primary-foreground'
                    : isToday
                      ? 'border-primary/60 bg-primary/10 text-foreground hover:bg-primary/15'
                      : count > 0
                        ? 'border-border bg-card text-foreground hover:bg-muted/60'
                        : 'border-border/60 bg-card/50 text-muted-foreground hover:text-foreground'
                )}
              >
                <span>
                  {day.weekday} {day.day}
                </span>
                {isToday && (
                  <span
                    className={cn(
                      'text-[10px] font-semibold uppercase tracking-wide',
                      isSelected ? 'text-primary-foreground/85' : 'text-primary'
                    )}
                  >
                    Today
                  </span>
                )}
                {count > 0 && (
                  <span
                    className={cn(
                      'font-mono text-[10px] tabular-nums',
                      isSelected ? 'text-primary-foreground/80' : 'text-muted-foreground'
                    )}
                  >
                    · {count}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* 4 compact KPI summary cards */}
      <div className='grid grid-cols-2 gap-3 xl:grid-cols-4'>
        <Card size='sm'>
          <CardHeader className='gap-1'>
            <CardDescription>Upcoming</CardDescription>
            <CardTitle className='font-mono text-2xl tabular-nums'>{upcomingCount}</CardTitle>
            <p className='text-muted-foreground text-[11px]'>
              {showAllDates ? 'In full schedule' : 'Scheduled this week'}
            </p>
          </CardHeader>
        </Card>
        <Card size='sm'>
          <CardHeader className='gap-1'>
            <CardDescription>Released</CardDescription>
            <CardTitle className='font-mono text-2xl tabular-nums'>{releasedCount}</CardTitle>
            <p className='text-muted-foreground text-[11px]'>Actual prints received</p>
          </CardHeader>
        </Card>
        <Card size='sm'>
          <CardHeader className='gap-1'>
            <CardDescription>Late / held</CardDescription>
            <CardTitle
              className={cn('font-mono text-2xl tabular-nums', issuesCount > 0 && 'text-bear')}
            >
              {issuesCount}
            </CardTitle>
            <p className='text-muted-foreground text-[11px]'>Past due date</p>
          </CardHeader>
        </Card>
        <Card size='sm'>
          <CardHeader className='gap-1'>
            <CardDescription>True-vintage</CardDescription>
            <CardTitle className='font-mono text-2xl tabular-nums'>
              {trueVintagePct !== null ? `${trueVintagePct}%` : '—'}
            </CardTitle>
            <p className='text-muted-foreground text-[11px]'>Safe for PIT backtests</p>
          </CardHeader>
        </Card>
      </div>

      {/* Two-pane layout: schedule card + sticky release inspector */}
      <div className='grid grid-cols-1 gap-4 xl:grid-cols-3'>
        <Card className='xl:col-span-2'>
          <CardHeader className='gap-3'>
            <div className='flex flex-wrap items-center justify-between gap-3'>
              <div>
                <CardTitle>Release schedule</CardTitle>
                <CardDescription>
                  Click any row to inspect timestamp provenance and market links.
                </CardDescription>
              </div>
              <div className='bg-muted flex items-center gap-1 rounded-lg p-1'>
                {STATUS_TABS.map((tab) => (
                  <button
                    key={tab.value}
                    type='button'
                    onClick={() => setStatusTab(tab.value)}
                    className={cn(
                      'rounded-md px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors',
                      statusTab === tab.value
                        ? 'bg-background text-foreground shadow-xs'
                        : 'text-muted-foreground hover:text-foreground'
                    )}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            <div className='grid grid-cols-1 gap-2 sm:grid-cols-[1fr_165px_175px_130px] has-[[data-impact]]:sm:grid-cols-[1fr_165px_175px_130px_130px]'>
              <div className='relative'>
                <Icons.search className='text-muted-foreground pointer-events-none absolute top-2.5 left-2.5 size-4' />
                <Input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder='Search indicator, country, or series ID…'
                  className='pl-8'
                  aria-label='Search economic releases'
                />
              </div>
              <NativeSelect
                value={scope}
                onChange={(e) => setScope(e.target.value as 'main' | 'all')}
                aria-label='Filter by economy scope'
              >
                <NativeSelectOption value='all'>All 87 countries</NativeSelectOption>
                <NativeSelectOption value='main'>Main economies</NativeSelectOption>
              </NativeSelect>
              <NativeSelect
                value={countryFilter}
                onChange={(e) => setCountryFilter(e.target.value)}
                aria-label='Filter by country'
              >
                <NativeSelectOption value='ALL'>All countries (87)</NativeSelectOption>
                {QUFIN_COUNTRY_LIST.map((c) => (
                  <NativeSelectOption key={c.iso3} value={c.iso3}>
                    {c.iso3} · {c.name}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
              <NativeSelect
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                aria-label='Filter by currency'
              >
                <NativeSelectOption value='ALL'>All currencies</NativeSelectOption>
                {QUFIN_CURRENCIES.map((c) => (
                  <NativeSelectOption key={c} value={c}>
                    {c}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
              {hasImpact && (
                <NativeSelect
                  value={impact}
                  onChange={(e) => setImpact(e.target.value)}
                  aria-label='Filter by impact'
                  data-impact
                >
                  <NativeSelectOption value='ALL'>All impact</NativeSelectOption>
                  <NativeSelectOption value='high'>High impact</NativeSelectOption>
                  <NativeSelectOption value='medium'>Medium impact</NativeSelectOption>
                  <NativeSelectOption value='low'>Low impact</NativeSelectOption>
                </NativeSelect>
              )}
            </div>
            <div className='flex flex-wrap items-center justify-between gap-2'>
              <div className='bg-muted inline-flex items-center gap-0.5 rounded-lg p-0.5'>
                {TIMING_TABS.map((t) => (
                  <button
                    key={t.value}
                    type='button'
                    onClick={() => setTimingFilter(t.value)}
                    className={cn(
                      'rounded-md px-3 py-1 text-xs font-medium whitespace-nowrap transition-colors',
                      timingFilter === t.value
                        ? 'bg-background text-foreground shadow-xs'
                        : 'text-muted-foreground hover:text-foreground'
                    )}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
              {!scopedEvents.some((e) => e.consensus !== null || e.surpriseSigma !== null) && (
                <p className='text-muted-foreground text-xs'>
                  &ldquo;Cons.&rdquo; and &ldquo;Surprise&rdquo; show &mdash; until a licensed
                  forecast feed is connected.
                </p>
              )}
            </div>
          </CardHeader>

          <CardContent className='px-0'>
            {groupedByDay.length === 0 ? (
              <div className='text-muted-foreground flex flex-col items-center gap-3 px-4 py-14 text-center text-sm'>
                <p>
                  {selectedDayKey
                    ? `No releases scheduled for ${formatDayHeader(selectedDayKey)}.`
                    : 'No releases match the active week and filters.'}
                </p>
                <div className='flex flex-wrap items-center justify-center gap-2'>
                  {selectedDayKey && (
                    <Button variant='outline' size='sm' onClick={() => setSelectedDayKey(null)}>
                      View full week
                    </Button>
                  )}
                  <Button variant='secondary' size='sm' onClick={clearAllFilters}>
                    Show all scheduled dates
                  </Button>
                </div>
              </div>
            ) : (
              <Table className='[&_td]:px-1.5 [&_th]:px-1.5 [&_td:first-child]:pl-4 [&_th:first-child]:pl-4'>
                <TableHeader>
                  <TableRow>
                    <TableHead className='w-[92px] pl-4'>Time</TableHead>
                    <TableHead className='w-[84px]'>Country</TableHead>
                    <TableHead>Release</TableHead>
                    <TableHead className='text-right'>Prev.</TableHead>
                    {hasForecastData && (
                      <TableHead className='hidden text-right sm:table-cell'>Cons.</TableHead>
                    )}
                    <TableHead className='text-right'>Actual</TableHead>
                    {hasForecastData && (
                      <TableHead className='hidden text-right md:table-cell'>Surprise</TableHead>
                    )}
                    <TableHead className='text-right'>Status</TableHead>
                    <TableHead className='w-[44px] pr-3 text-right'>
                      <span className='sr-only'>Add to calendar</span>
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {groupedByDay.map(([dayKey, events]) => {
                    const outCount = events.filter((e) => e.status === 'live').length;
                    const dueCount = events.filter((e) => e.status === 'expected').length;
                    const issueCount = events.filter(
                      (e) => e.status === 'delayed' || e.status === 'quarantined'
                    ).length;
                    const summaryParts = [
                      dueCount > 0 ? `${dueCount} due` : null,
                      outCount > 0 ? `${outCount} out` : null,
                      issueCount > 0 ? `${issueCount} late/held` : null
                    ].filter(Boolean);

                    return (
                      <Fragment key={dayKey}>
                        <TableRow className='bg-muted/45 hover:bg-muted/45 border-y'>
                          <TableCell colSpan={hasForecastData ? 9 : 7} className='py-2 pr-4 pl-4'>
                            <div className='flex flex-wrap items-center justify-between gap-2'>
                              <div className='flex items-center gap-2 text-xs font-semibold'>
                                <Icons.calendar className='text-primary size-3.5' />
                                <span>
                                  {dayKey ? formatDayHeader(dayKey) : 'No published date'}
                                </span>
                                {dayKey === todayKey && (
                                  <span className='text-primary text-[10px] font-semibold uppercase tracking-wider'>
                                    · Today
                                  </span>
                                )}
                              </div>
                              <div className='text-muted-foreground font-mono text-[11px] tabular-nums'>
                                {summaryParts.join(' · ')}
                              </div>
                            </div>
                          </TableCell>
                        </TableRow>

                        {events.map((event, idx) => {
                          const isActive = selected?.id === event.id;
                          const timeLabel = timeOf(event);
                          const prevTimeLabel = idx > 0 ? timeOf(events[idx - 1]) : null;
                          const showTime = timeLabel !== prevTimeLabel;

                          return (
                            <TableRow
                              key={event.id}
                              data-state={isActive ? 'selected' : undefined}
                              onClick={() => setSelectedId(event.id)}
                              tabIndex={0}
                              onKeyDown={(e) => {
                                if (e.key === 'Enter' || e.key === ' ') {
                                  e.preventDefault();
                                  setSelectedId(event.id);
                                }
                              }}
                              className={cn(
                                'cursor-pointer transition-colors outline-none focus-visible:ring-1 focus-visible:ring-ring',
                                isActive &&
                                  'bg-accent/70 hover:bg-accent/80 shadow-[inset_2px_0_0_var(--primary)]'
                              )}
                            >
                              <TableCell className='pl-4 font-mono text-xs whitespace-nowrap tabular-nums'>
                                {showTime ? (
                                  <span className='text-foreground font-medium'>{timeLabel}</span>
                                ) : (
                                  <span className='sr-only'>{timeLabel}</span>
                                )}
                              </TableCell>
                              <TableCell>
                                <div className='flex items-center gap-1.5 whitespace-nowrap'>
                                  <CountryFlag
                                    countryCode={event.countryCode}
                                    currency={event.currency}
                                    countryName={event.country}
                                    size='md'
                                  />
                                  <span className='font-mono text-xs font-medium'>
                                    {event.currency}
                                  </span>
                                </div>
                              </TableCell>
                              <TableCell className='w-full max-w-0 min-w-[150px]'>
                                <div className='flex min-w-0 items-center gap-2'>
                                  {event.impact && <ImpactDots impact={event.impact} />}
                                  <span className='truncate font-medium' title={event.indicator}>
                                    {formatShortIndicator(event.indicator, event.country)}
                                  </span>
                                </div>
                                <div className='text-muted-foreground mt-0.5 flex flex-wrap items-center gap-x-1.5 text-xs'>
                                  <span>
                                    {event.country} · {event.period}
                                  </span>
                                  {event.timingClass && (
                                    <>
                                      <span aria-hidden='true'>·</span>
                                      <span
                                        className={cn(
                                          'font-medium',
                                          TIMING_TEXT_CLASS[event.timingClass]
                                        )}
                                      >
                                        {TIMING_LABEL[event.timingClass]}
                                      </span>
                                    </>
                                  )}
                                </div>
                              </TableCell>
                              <TableCell className='text-right font-mono text-xs tabular-nums'>
                                {event.previous}
                              </TableCell>
                              {hasForecastData && (
                                <TableCell className='hidden text-right font-mono text-xs tabular-nums sm:table-cell'>
                                  {event.consensus ?? '—'}
                                </TableCell>
                              )}
                              <TableCell className='text-right font-mono text-xs font-semibold tabular-nums'>
                                {event.actual ?? '—'}
                              </TableCell>
                              {hasForecastData && (
                                <TableCell
                                  className={cn(
                                    'hidden text-right font-mono text-xs tabular-nums md:table-cell',
                                    event.surpriseSigma !== null &&
                                      event.surpriseSigma > 0 &&
                                      'text-bull',
                                    event.surpriseSigma !== null &&
                                      event.surpriseSigma < 0 &&
                                      'text-bear'
                                  )}
                                >
                                  {event.surpriseSigma === null
                                    ? '—'
                                    : `${event.surpriseSigma > 0 ? '+' : ''}${event.surpriseSigma.toFixed(1)}σ`}
                                </TableCell>
                              )}
                              <TableCell
                                className={cn(
                                  'text-right text-xs font-medium whitespace-nowrap',
                                  event.status === 'quarantined' && 'text-bear',
                                  event.status === 'delayed' && 'text-amber-500',
                                  event.status === 'live' && 'text-bull',
                                  event.status === 'expected' && 'text-muted-foreground'
                                )}
                              >
                                {STATUS_LABEL[event.status]}
                              </TableCell>
                              <TableCell className='pr-3 text-right'>
                                <Button
                                  variant='ghost'
                                  size='icon-sm'
                                  aria-label={`Add ${event.indicator} to calendar`}
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleExportIcs(event);
                                  }}
                                >
                                  <Icons.calendarPlus className='text-muted-foreground size-3.5' />
                                </Button>
                              </TableCell>
                            </TableRow>
                          );
                        })}
                      </Fragment>
                    );
                  })}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>

        {/* Right-side sticky Release Inspector */}
        <Card className='xl:sticky xl:top-4 xl:col-span-1 xl:self-start'>
          {selected ? (
            <>
              <CardHeader className='gap-2'>
                <div className='flex items-center justify-between gap-2'>
                  <div className='flex items-center gap-2'>
                    <CountryFlag
                      countryCode={selected.countryCode}
                      currency={selected.currency}
                      countryName={selected.country}
                      size='lg'
                    />
                    <span className='text-muted-foreground text-xs font-medium'>
                      {selected.country} · {selected.currency} · {selected.period}
                    </span>
                  </div>
                  <div className='flex items-center gap-2'>
                    {selected.timingClass && (
                      <span
                        className={cn(
                          'inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium',
                          TIMING_BADGE_CLASS[selected.timingClass]
                        )}
                      >
                        {TIMING_LABEL[selected.timingClass]}
                      </span>
                    )}
                    {selected.impact && <ImpactDots impact={selected.impact} />}
                  </div>
                </div>
                <CardTitle className='text-base leading-snug'>{selected.indicator}</CardTitle>
              </CardHeader>

              <CardContent className='flex flex-col gap-5 text-sm'>
                {selected.quarantineNote && (
                  <div className='border-destructive/40 bg-destructive/5 rounded-lg border p-3 text-xs'>
                    <div className='text-destructive mb-1 font-medium'>
                      {selected.quarantineState === 'held'
                        ? 'Auto-scoring paused'
                        : 'Data check notice'}
                    </div>
                    <p className='text-muted-foreground leading-relaxed'>
                      {selected.quarantineNote}
                    </p>
                  </div>
                )}

                {selected.scheduleNote && (
                  <p className='rounded-lg border p-3 text-xs'>{selected.scheduleNote}</p>
                )}

                <div>
                  <div className='text-muted-foreground mb-1.5 text-xs font-medium'>
                    Cached macro note
                  </div>
                  <p className='text-foreground text-[13px] leading-relaxed'>
                    {selected.cachedBrief || 'No release note for this figure.'}
                  </p>
                </div>

                <dl className='grid grid-cols-[118px_1fr] gap-x-3 gap-y-2 border-t pt-4 text-xs'>
                  <dt className='text-muted-foreground'>Series ID</dt>
                  <dd className='font-mono break-all'>{selected.seriesId}</dd>
                  <dt className='text-muted-foreground'>Publisher</dt>
                  <dd>{selected.publisher}</dd>
                  <dt className='text-muted-foreground'>Scheduled (UTC)</dt>
                  <dd className='font-mono tabular-nums'>{scheduled(selected, 'utc')}</dd>
                  <dt className='text-muted-foreground'>Scheduled (local)</dt>
                  <dd className='font-mono tabular-nums'>{scheduled(selected, 'local')}</dd>
                  <dt className='text-muted-foreground'>Known at (UTC)</dt>
                  <dd className='font-mono tabular-nums'>
                    {selected.knownAtUtc
                      ? formatFullDateTime(selected.knownAtUtc, 'utc')
                      : selected.status === 'live'
                        ? 'Not recorded'
                        : 'Pending release'}
                  </dd>
                  <dt className='text-muted-foreground'>Actual / Prev.</dt>
                  <dd className='font-mono tabular-nums'>
                    <span className='font-semibold'>{selected.actual ?? '—'}</span>
                    <span className='text-muted-foreground'> / {selected.previous}</span>
                  </dd>
                  <dt className='text-muted-foreground'>Timing class</dt>
                  <dd
                    className={
                      selected.timingClass ? TIMING_TEXT_CLASS[selected.timingClass] : undefined
                    }
                  >
                    {selected.timingClass ? TIMING_LABEL[selected.timingClass] : '—'}
                  </dd>
                  <dt className='text-muted-foreground'>Unit</dt>
                  <dd>{selected.unit}</dd>
                  <dt className='text-muted-foreground'>PIT quality</dt>
                  <dd>{selected.pitQuality ? PIT_LABEL[selected.pitQuality] : '—'}</dd>
                  <dt className='text-muted-foreground'>Display license</dt>
                  <dd>
                    {selected.redistributionAllowed == null
                      ? '—'
                      : selected.redistributionAllowed
                        ? 'Cleared for display'
                        : 'Restricted'}
                  </dd>
                </dl>

                <div className='flex flex-col gap-3 border-t pt-4'>
                  <Button
                    variant='outline'
                    size='sm'
                    className='w-full justify-center'
                    onClick={() => handleExportIcs(selected)}
                  >
                    <Icons.calendarPlus className='size-4' />
                    Add to calendar (.ics)
                  </Button>

                  {(selected.pairs?.length ?? 0) > 0 && (
                    <div className='flex flex-col gap-2'>
                      <div className='text-muted-foreground text-xs font-medium'>
                        Affected pairs
                      </div>
                      <div className='flex flex-wrap gap-2'>
                        {(selected.pairs ?? []).map((pair) => (
                          <Button
                            key={pair}
                            variant='outline'
                            size='sm'
                            nativeButton={false}
                            render={
                              <Link
                                href={`/dashboard/markets/${pair}`}
                                aria-label={`Inspect ${pair}`}
                              />
                            }
                          >
                            {pair}
                            <Icons.arrowRight className='size-3.5' />
                          </Button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </CardContent>
            </>
          ) : (
            <CardContent className='text-muted-foreground py-12 text-center text-sm'>
              Select a release to inspect its brief and timestamp provenance.
            </CardContent>
          )}
        </Card>
      </div>
    </div>
  );
}
