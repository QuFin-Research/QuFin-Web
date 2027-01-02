'use client';

import { useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { parseAsString, useQueryState } from 'nuqs';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { calendarQueries } from '../api/queries';
import { calendarAvailable, streamUrl } from '../api/service';
import type { CalendarRelease, CalendarWindow, LiveFigure } from '../api/types';
import {
  delayText,
  hasDay,
  isLate,
  localDay,
  periods,
  releaseTime,
  valueText,
  withFigure
} from '../lib/calendar';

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

function useWindow(): CalendarWindow | null {
  const seen = useSyncExternalStore(never, viewerNow, () => null);
  return useMemo(() => {
    if (!seen) return null;
    const [today, tz] = seen.split(' ');
    const now = new Date(`${today}T12:00`);
    return { from: localDay(now, -1), to: localDay(now, 7), tz };
  }, [seen]);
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

function Release({ release, now }: { release: CalendarRelease; now: Date }) {
  const late = isLate(release, now);
  const name = release.releaseName ?? release.publisher ?? release.events[0].title;
  const where =
    release.countries.length > 3 ? `${release.countries.length} countries` : release.countries;
  return (
    <details className='group border-b last:border-b-0'>
      <summary className='hover:bg-muted/50 grid cursor-pointer grid-cols-[7.5rem_1fr_auto] items-center gap-3 px-3 py-2 text-sm'>
        <span className='text-muted-foreground tabular-nums'>
          {hasDay(release) ? releaseTime(release) : 'No date'}
        </span>
        <span className='min-w-0'>
          <span className='font-medium'>{name}</span>{' '}
          <span className='text-muted-foreground'>{[where].flat().join(', ')}</span>
          <span className='text-muted-foreground'> · for {periods(release.events)}</span>
          {release.scheduleNote && (
            <span className='text-muted-foreground block text-xs'>{release.scheduleNote}</span>
          )}
        </span>
        <Badge
          variant={release.status === 'released' ? 'default' : late ? 'destructive' : 'outline'}
        >
          {release.status === 'released' ? 'Out' : late ? 'Late' : `${release.indicators} to come`}
        </Badge>
      </summary>
      <table className='w-full text-sm'>
        <thead className='text-muted-foreground'>
          <tr>
            <th className='px-3 py-1 text-left font-normal'>Indicator</th>
            <th className='px-3 py-1 text-right font-normal'>Previous</th>
            <th className='px-3 py-1 text-right font-normal'>Actual</th>
          </tr>
        </thead>
        <tbody>
          {release.events.map((e) => (
            <tr key={`${e.seriesId}-${e.period}`} className='border-t'>
              <td className='px-3 py-1'>
                {e.title}
                <span className='text-muted-foreground block text-xs'>
                  {[e.country, periods([e]), e.units, delayText(e.delaySeconds)]
                    .filter(Boolean)
                    .join(' · ')}
                </span>
              </td>
              <td className='px-3 py-1 text-right tabular-nums'>{valueText(e.previousValue)}</td>
              <td className='px-3 py-1 text-right font-medium tabular-nums'>
                {valueText(e.actualValue)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}

/** Releases from yesterday to a week ahead, filled in as the figures arrive. */
export function CalendarView() {
  const window = useWindow();
  const [country, setCountry] = useQueryState('country', parseAsString.withDefault(''));
  const enabled = calendarAvailable && window !== null;
  const live = useLiveFigures(enabled);
  const now = useNow();
  const { data, error } = useQuery({
    ...calendarQueries.releases(window ?? { from: '', to: '', tz: '' }),
    enabled
  });

  if (!calendarAvailable) {
    return <p className='text-sm'>Set NEXT_PUBLIC_API_URL to connect the calendar.</p>;
  }
  if (error) return <p className='text-sm'>Could not load the calendar: {error.message}</p>;
  if (!data || !window) return <Skeleton className='h-64 w-full rounded-xl' />;

  const wanted = country.trim().toUpperCase();
  const shown = wanted ? data.filter((r) => r.countries.some((c) => c.startsWith(wanted))) : data;
  const days = Map.groupBy(shown.filter(hasDay), (release) => release.localDate);
  const undated = shown.filter((release) => !hasDay(release));
  return (
    <div className='space-y-4'>
      <div className='flex flex-wrap items-center gap-3'>
        <Input
          aria-label='Country code'
          placeholder='Country, e.g. USA'
          className='w-44'
          value={country}
          onChange={(e) => void setCountry(e.target.value || null)}
        />
        <Badge variant={live ? 'default' : 'outline'}>{live ? 'Live' : 'Not connected'}</Badge>
        <span className='text-muted-foreground text-sm'>Times in {window.tz}</span>
      </div>
      {shown.length === 0 && <p className='text-sm'>No releases for this choice.</p>}
      {[...days].map(([day, releases]) => (
        <section key={day}>
          <h2 className='mb-1 text-sm font-semibold'>
            {new Date(`${day}T00:00`).toLocaleDateString(undefined, {
              weekday: 'long',
              day: 'numeric',
              month: 'long'
            })}
          </h2>
          <div className='rounded-lg border'>
            {releases.map((release) => (
              <Release
                key={`${release.publisher}-${release.releaseName}-${release.releaseDate}-${release.releaseAt}-${release.estimated}`}
                release={release}
                now={now}
              />
            ))}
          </div>
        </section>
      ))}
      {undated.length > 0 && (
        <section>
          <h2 className='mb-1 text-sm font-semibold'>No published date</h2>
          <div className='rounded-lg border'>
            {undated.map((release) => (
              <Release
                key={`${release.publisher}-${release.releaseName}-${release.releaseDate}-${release.scheduleStatus}`}
                release={release}
                now={now}
              />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
