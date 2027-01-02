'use client';

import { useMemo } from 'react';
import { IconArrowRight } from '@tabler/icons-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { cn } from '@/lib/utils';
import type { OpsAlert, CoverageSummary } from '../../api/types';
import {
  closedByCloseMatch,
  collectNext,
  filterCells,
  groupBy,
  heldShare,
  tally,
  TIMING_LABEL,
  TIMING_NOTE,
  TIMINGS,
  topicLabel,
  type Cell,
  type Tally
} from '../../lib/coverage';
import { Choice, CoverageBar, Nothing, ScopeChoice, TimingBadge, useHealthView } from './parts';

const NEXT = 10;
const COUNTRIES = 10;

function Tile({
  label,
  value,
  note,
  onOpen
}: {
  label: string;
  value: string;
  note: string;
  onOpen: () => void;
}) {
  return (
    <button
      type='button'
      onClick={onOpen}
      className='bg-card hover:bg-muted/50 focus-visible:ring-ring rounded-xl border p-4 text-left outline-none focus-visible:ring-2'
    >
      <div className='text-muted-foreground flex items-center justify-between text-xs'>
        {label}
        <IconArrowRight className='size-3.5' aria-hidden />
      </div>
      <div className='mt-1 text-2xl font-semibold tabular-nums'>{value}</div>
      <div className='text-muted-foreground mt-1 text-xs'>{note}</div>
    </button>
  );
}

function MissingRow({
  label,
  note,
  count,
  onOpen
}: {
  label: string;
  note?: string;
  count: Tally;
  onOpen: () => void;
}) {
  return (
    <button
      type='button'
      onClick={onOpen}
      className='hover:bg-muted/50 focus-visible:ring-ring block w-full self-start rounded-lg px-2 py-2 text-left outline-none focus-visible:ring-2'
    >
      <div className='flex items-baseline justify-between gap-3 text-sm'>
        <span className='min-w-0'>
          <span className='font-medium'>{label}</span>
          {note ? <span className='text-muted-foreground text-xs'> {note}</span> : null}
        </span>
        <span className='shrink-0 tabular-nums'>
          <span className='font-semibold'>{count.missing.toLocaleString()}</span>
          <span className='text-muted-foreground text-xs'> missing · {heldShare(count)}% held</span>
        </span>
      </div>
      <CoverageBar count={count} className='mt-1.5' />
    </button>
  );
}

export function OverviewTab({
  coverage,
  alerts,
  cells
}: {
  coverage: CoverageSummary;
  alerts: OpsAlert[];
  cells: Cell[];
}) {
  const [view, setView] = useHealthView();
  const scoped = useMemo(
    () => filterCells(cells, { scope: view.scope, timing: 'all', topic: 'all', search: '' }),
    [cells, view.scope]
  );
  const total = tally(scoped);
  const topics = [...groupBy(scoped, (c) => c.indicator.topic)]
    .map(([topic, group]) => ({ topic, count: tally(group) }))
    .toSorted((a, b) => b.count.missing - a.count.missing);
  const next = collectNext(scoped, view.timing, NEXT);
  const countries = [...groupBy(scoped, (c) => c.country.iso3).values()]
    .map((group) => ({
      country: group[0]!.country,
      count: tally(group),
      leading: tally(group.filter((c) => c.indicator.timing === 'leading')).missing
    }))
    .toSorted(
      (a, b) =>
        Number(b.country.main) - Number(a.country.main) ||
        b.leading - a.leading ||
        b.count.missing - a.count.missing
    )
    .slice(0, COUNTRIES);
  const closed = closedByCloseMatch(coverage.proxies, new Set(scoped.map((c) => c.country.iso3)));
  const open = coverage.historyLimits.filter((h) => h.reasonOpen || h.openDecision).length;
  const blocked = coverage.sourceHealth.filter((s) => s.breakerTripped).length;
  const openMissing = (over: Partial<typeof view>) =>
    setView({ tab: 'missing', timing: 'all', topic: 'all', q: '', ...over });

  return (
    <div className='space-y-4'>
      {alerts.length > 0 ? (
        <Card className='border-amber-500/50'>
          <CardHeader>
            <CardTitle>Needs you now</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className='space-y-2 text-sm'>
              {alerts.map((a) => (
                <li key={a.title}>
                  <span className={cn('font-medium', a.level === 'error' && 'text-destructive')}>
                    {a.title}.
                  </span>{' '}
                  <span className='text-muted-foreground break-words'>{a.detail}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      ) : null}

      <div className='flex flex-wrap items-center justify-between gap-2'>
        <h3 className='text-sm font-medium'>
          {coverage.globalIndicators} indicators that every economy could have
        </h3>
        <ScopeChoice />
      </div>
      <div className='grid gap-3 sm:grid-cols-2 xl:grid-cols-4'>
        <Tile
          label='Held'
          value={`${heldShare(total)}%`}
          note={`${total.held.toLocaleString()} country-indicator pairs; ${closed} gaps closed via close match, no new data loaded`}
          onOpen={() => openMissing({ by: 'country' })}
        />
        <Tile
          label='Missing'
          value={total.missing.toLocaleString()}
          note='pairs not collected yet'
          onOpen={() => openMissing({ by: 'indicator' })}
        />
        <Tile
          label='Overdue'
          value={String(coverage.lateSeries.length)}
          note={
            blocked
              ? `series, all economies; ${blocked} ${blocked === 1 ? 'source' : 'sources'} blocked`
              : 'series past their release, all economies'
          }
          onOpen={() => setView({ tab: 'overdue', q: '' })}
        />
        <Tile
          label='Short history'
          value={String(coverage.historyLimits.length)}
          note={`series, all economies; reason still unknown for ${open}`}
          onOpen={() => setView({ tab: 'history', notes: 'all', q: '' })}
        />
      </div>

      <div className='grid gap-4 lg:grid-cols-5'>
        <Card className='lg:col-span-2'>
          <CardHeader>
            <CardTitle>Missing by timing</CardTitle>
            <CardDescription>
              Leading indicators say where an economy is going, so they matter most for a forecast.
            </CardDescription>
          </CardHeader>
          <CardContent className='space-y-1'>
            {TIMINGS.map((timing) => (
              <MissingRow
                key={timing}
                label={TIMING_LABEL[timing]}
                note={TIMING_NOTE[timing]}
                count={tally(scoped.filter((c) => c.indicator.timing === timing))}
                onOpen={() => openMissing({ timing })}
              />
            ))}
            <p className='text-muted-foreground flex flex-wrap gap-x-4 px-2 pt-2 text-xs'>
              <span className='inline-flex items-center gap-1.5'>
                <span className='bg-primary size-2 rounded-full' /> held
              </span>
              <span className='inline-flex items-center gap-1.5'>
                <span className='size-2 rounded-full bg-amber-500' /> overdue
              </span>
              <span className='inline-flex items-center gap-1.5'>
                <span className='bg-muted size-2 rounded-full border' /> missing
              </span>
            </p>
          </CardContent>
        </Card>
        <Card className='lg:col-span-3'>
          <CardHeader>
            <CardTitle>Missing by topic</CardTitle>
            <CardDescription>
              The most missing first. Press a row to see it in full.
            </CardDescription>
          </CardHeader>
          <CardContent className='grid gap-x-4 gap-y-1 sm:grid-cols-2'>
            {topics.map(({ topic, count }) => (
              <MissingRow
                key={topic}
                label={topicLabel(topic)}
                count={count}
                onOpen={() => openMissing({ topic })}
              />
            ))}
          </CardContent>
        </Card>
      </div>

      <div className='grid gap-4 lg:grid-cols-2'>
        <Card>
          <CardHeader>
            <CardTitle>Collect next</CardTitle>
            <CardDescription>
              The indicators most of the 20 main currencies lack, then those most countries lack.
            </CardDescription>
            <Choice
              label='Timing'
              value={view.timing}
              onChange={(timing) => setView({ timing })}
              options={[
                { value: 'all', label: 'All' },
                ...TIMINGS.map((t) => ({ value: t, label: TIMING_LABEL[t] }))
              ]}
            />
          </CardHeader>
          <CardContent>
            {next.length === 0 ? <Nothing>Nothing is missing here.</Nothing> : null}
            <ol className='divide-y text-sm'>
              {next.map((n) => (
                <li key={n.indicator.concept}>
                  <button
                    type='button'
                    onClick={() => openMissing({ by: 'indicator', q: n.indicator.indicator })}
                    className='hover:bg-muted/50 focus-visible:ring-ring flex w-full flex-wrap items-center gap-x-3 gap-y-1 rounded-md px-2 py-2 text-left outline-none focus-visible:ring-2'
                  >
                    <span className='min-w-0 flex-1 basis-40 font-medium'>
                      {n.indicator.indicator}
                    </span>
                    <TimingBadge timing={n.indicator.timing} />
                    <span className='text-muted-foreground text-xs tabular-nums'>
                      {n.main.length} main{view.scope === 'all' ? `, ${n.all} in all` : ''}
                    </span>
                  </button>
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Economies to finish first</CardTitle>
            <CardDescription>
              Main currencies that lack the most leading indicators.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ol className='divide-y text-sm'>
              {countries.map(({ country, count, leading }) => (
                <li key={country.iso3}>
                  <button
                    type='button'
                    onClick={() => openMissing({ by: 'country', q: country.country })}
                    className='hover:bg-muted/50 focus-visible:ring-ring flex w-full items-center gap-3 rounded-md px-2 py-2 text-left outline-none focus-visible:ring-2'
                  >
                    <span className='min-w-0 flex-1 font-medium'>{country.country}</span>
                    <TimingBadge timing='leading' count={leading} />
                    <span className='text-muted-foreground w-32 text-right text-xs tabular-nums'>
                      {count.missing} in all · {heldShare(count)}% held
                    </span>
                  </button>
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
