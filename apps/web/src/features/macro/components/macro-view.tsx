'use client';

import { useState } from 'react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { CartesianGrid, Line, LineChart, XAxis, YAxis } from 'recharts';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig
} from '@/components/ui/chart';
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from '@/components/ui/empty';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow
} from '@/components/ui/table';
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { changeUnit, yearOnYear, type ChartView } from '../lib/change-view';
import { FRESHNESS_LABEL } from '@/lib/data-quality';
import { LATE_WEIGHT, dataHealth, range } from '../lib/data-checks';
import { cn } from '@/lib/utils';
import { macroQueries } from '../api/queries';
import { macroAvailable } from '../api/service';
import type { BusinessCycle, MacroSeries, MacroSeriesSummary, SeriesChange } from '../api/types';
import { DisclaimerBadge, DisclaimerBox } from './disclaimers';

type CycleFilter = BusinessCycle | 'all';

const CYCLES: { value: CycleFilter; label: string; hint: string }[] = [
  { value: 'all', label: 'All', hint: 'Every series in the point-in-time store.' },
  {
    value: 'leading',
    label: 'Leading',
    hint: 'Tend to turn before the economy: orders, permits, hours, claims, the yield curve, sentiment.'
  },
  {
    value: 'coincident',
    label: 'Coincident',
    hint: 'Move with the economy: output, income, sales and payrolls.'
  },
  {
    value: 'lagging',
    label: 'Lagging',
    hint: 'Turn after the economy: unemployment duration, unit labour costs, services inflation, credit.'
  }
];

const chartConfig = {
  latest: { label: 'Latest', color: 'var(--chart-1)' },
  asOf: { label: 'As published then', color: 'var(--chart-3)' }
} satisfies ChartConfig;

const fmt = (v: number | null | undefined) =>
  v === null || v === undefined ? '—' : v.toLocaleString('en-US', { maximumFractionDigits: 3 });

/** Years back from the series' last period: five are shown, one more feeds the change view. */
function yearsBack(series: MacroSeriesSummary, years: number) {
  if (!series.lastPeriod) return undefined;
  const d = new Date(`${series.lastPeriod}T00:00:00Z`);
  d.setUTCFullYear(d.getUTCFullYear() - years);
  return d.toISOString().slice(0, 10);
}

const formatChange = (c: SeriesChange) =>
  `${c.value > 0 ? '+' : ''}${c.value.toLocaleString('en-US', { maximumFractionDigits: 2 })}${c.unit === 'pt' ? ' pt' : '%'}`;

/** Latest moves: percent for quantities, points for rates and indexes, in one vintage. */
function ChangeCell({ series }: { series: MacroSeriesSummary }) {
  if (series.changes.length === 0) return <span className='text-muted-foreground'>—</span>;
  return (
    <div className='flex flex-col items-end gap-0.5'>
      {series.changes.map((c) => (
        <span
          key={c.horizon}
          className={cn(
            c.value > 0 ? 'text-bull' : c.value < 0 ? 'text-bear' : 'text-muted-foreground'
          )}
          title={c.unit === '% ann.' ? 'Annualised' : undefined}
        >
          <span className='text-muted-foreground mr-1'>{c.horizon}</span>
          {formatChange(c)}
          {c.unit === '% ann.' ? ' ann.' : ''}
        </span>
      ))}
      {series.publishedAsChange && (
        <span className='text-muted-foreground'>published as a growth rate</span>
      )}
    </div>
  );
}

/** For professionals: the source's official title, series code and publisher. */
function officialTooltip(s: MacroSeries) {
  return `${s.title}\nSource code: ${s.id}${s.sourceName ? `\nPublisher: ${s.sourceName}` : ''}`;
}

function StatusBadge({ series }: { series: MacroSeriesSummary }) {
  const f = series.freshness;
  return (
    <Badge
      variant={f.usable ? 'outline' : 'destructive'}
      title={f.reason}
      className='whitespace-nowrap'
    >
      {FRESHNESS_LABEL[f.status]}
      {f.status === 'overdue' && f.daysOverdue > 0 ? ` ${f.daysOverdue}d` : ''}
    </Badge>
  );
}

function Stat({
  label,
  value,
  hint,
  bad
}: {
  label: string;
  value: string;
  hint: string;
  bad?: boolean;
}) {
  return (
    <div className='flex flex-col gap-0.5 rounded-lg border p-3'>
      <span className='text-muted-foreground text-xs'>{label}</span>
      <span className={cn('text-2xl font-semibold tabular-nums', bad && 'text-destructive')}>
        {value}
      </span>
      <span className='text-muted-foreground text-xs'>{hint}</span>
    </div>
  );
}

/** Series that must not be used, and series that reach QuFin late (lower weight). */
function DataChecks({ list }: { list: MacroSeriesSummary[] }) {
  const health = dataHealth(list);
  return (
    <div className='flex flex-col gap-3'>
      {health.unusable.length > 0 && (
        <Alert variant='destructive'>
          <AlertTitle>
            {health.unusable.length} series not usable: excluded from signals and scorecards
          </AlertTitle>
          <AlertDescription>
            <ul className='list-disc pl-4'>
              {health.unusable.map((s) => (
                <li key={s.id}>
                  <span className='font-medium'>{s.name}</span> ({s.sourceName ?? 'unknown source'}
                  ): {s.freshness.reason}
                </li>
              ))}
            </ul>
          </AlertDescription>
        </Alert>
      )}
      <Card>
        <CardHeader>
          <CardTitle>Data health</CardTitle>
          <CardDescription>
            Each series is checked against its frequency and usual release lag after every load.
            Data that reaches QuFin long after its period ended counts for less in scorecards: the
            weight halves for every 60 days.
          </CardDescription>
        </CardHeader>
        <CardContent className='flex flex-col gap-4'>
          <div className='grid grid-cols-2 gap-3 lg:grid-cols-4'>
            <Stat
              label='On release schedule'
              value={`${health.usable} of ${health.total}`}
              hint='Latest period fits its usual release lag'
            />
            <Stat
              label='Not usable'
              value={String(health.unusable.length)}
              hint='Overdue or discontinued, left out of scores'
              bad={health.unusable.length > 0}
            />
            <Stat
              label='Arrive late'
              value={String(health.lateCount)}
              hint={`Weight under ${LATE_WEIGHT.toFixed(2)} in scorecards`}
            />
            <Stat
              label='Delayed at FRED'
              value={String(health.delayed.length)}
              hint='FRED shows them after the source does'
            />
          </div>
          <div className='grid grid-cols-1 gap-4 xl:grid-cols-2'>
            {health.late.length > 0 && (
              <div className='flex flex-col gap-2'>
                <h3 className='text-sm font-medium'>Reach QuFin late (lowest weight first)</h3>
                <div className='max-h-72 overflow-y-auto rounded-lg border'>
                  <Table>
                    <TableHeader className='bg-card sticky top-0'>
                      <TableRow>
                        <TableHead className='pl-3'>Indicator</TableHead>
                        <TableHead className='text-right'>Series</TableHead>
                        <TableHead className='text-right'>Weight</TableHead>
                        <TableHead className='pr-3 text-right'>Days after period</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {health.late.map((g) => (
                        <TableRow key={g.name}>
                          <TableCell className='pl-3'>
                            <span className='text-sm font-medium'>{g.name}</span>
                            <span className='text-muted-foreground block text-xs'>
                              {g.publishers.join(', ')}
                            </span>
                          </TableCell>
                          <TableCell className='text-right font-mono text-xs tabular-nums'>
                            {g.count}
                          </TableCell>
                          <TableCell className='text-right font-mono text-xs tabular-nums'>
                            {range(g.minWeight, g.maxWeight)}
                          </TableCell>
                          <TableCell className='pr-3 text-right font-mono text-xs tabular-nums'>
                            {range(g.minDays, g.maxDays, 0)}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </div>
            )}
            {health.delayed.length > 0 && (
              <div className='flex flex-col gap-2'>
                <h3 className='text-sm font-medium'>Delayed at FRED (licensing)</h3>
                <div className='max-h-72 overflow-y-auto rounded-lg border'>
                  <Table>
                    <TableHeader className='bg-card sticky top-0'>
                      <TableRow>
                        <TableHead className='pl-3'>Series</TableHead>
                        <TableHead className='text-right'>FRED delay</TableHead>
                        <TableHead className='pr-3 text-right'>Weight</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {health.delayed.map((s) => (
                        <TableRow key={s.id}>
                          <TableCell className='pl-3'>
                            <span className='text-sm font-medium'>{s.name}</span>
                            <span className='text-muted-foreground block text-xs'>
                              {s.sourceName}
                            </span>
                            {s.timeliness.delayNote && (
                              <span
                                className='text-muted-foreground/80 block max-w-md text-xs'
                                title={s.timeliness.delayNote}
                              >
                                {s.timeliness.delayNote}
                              </span>
                            )}
                          </TableCell>
                          <TableCell className='text-right font-mono text-xs tabular-nums'>
                            {s.timeliness.fredDelayDays} days
                          </TableCell>
                          <TableCell className='pr-3 text-right font-mono text-xs tabular-nums'>
                            {s.timeliness.weight.toFixed(2)}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </div>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function SetupHint() {
  return (
    <Empty className='border'>
      <EmptyHeader>
        <EmptyTitle>No macro data yet</EmptyTitle>
        <EmptyDescription>
          {macroAvailable ? (
            <>
              Load the FRED/ALFRED series with a free FRED API key: set QUFIN_FRED_API_KEY in
              services/api/.env, then run{' '}
              <code className='bg-muted rounded px-1 font-mono text-xs'>
                uv run --directory services/api python -m app.cli ingest-fred
              </code>
            </>
          ) : (
            'Macro data comes from the QuFin API. Set NEXT_PUBLIC_API_URL to connect it.'
          )}
        </EmptyDescription>
      </EmptyHeader>
    </Empty>
  );
}

export function MacroView() {
  const { data: list, error } = useQuery(macroQueries.list());
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [cycle, setCycle] = useState<CycleFilter>('all');
  const [asOf, setAsOf] = useState('');
  const [period, setPeriod] = useState<string | null>(null);
  const [view, setView] = useState<ChartView>('actual');

  const visible = cycle === 'all' ? list : list?.filter((s) => s.cycle === cycle);
  const selected = visible?.find((s) => s.id === selectedId) ?? visible?.[0] ?? list?.[0];
  const start = selected ? yearsBack(selected, 6) : undefined;
  const shownFrom = selected ? yearsBack(selected, 5) : undefined;

  const latest = useQuery({
    ...macroQueries.series(selected?.id ?? '', { start }),
    enabled: !!selected,
    placeholderData: keepPreviousData
  });
  const past = useQuery({
    ...macroQueries.series(selected?.id ?? '', { start, asOf }),
    enabled: !!selected && !!asOf,
    placeholderData: keepPreviousData
  });
  const revisionPeriod = period ?? latest.data?.observations.at(-1)?.period ?? null;
  const revisions = useQuery({
    ...macroQueries.revisions(selected?.id ?? '', revisionPeriod ?? ''),
    enabled: !!selected && !!revisionPeriod
  });

  if (error) {
    return (
      <Empty className='border'>
        <EmptyHeader>
          <EmptyTitle>Could not load macro data</EmptyTitle>
          <EmptyDescription>{error.message}</EmptyDescription>
        </EmptyHeader>
      </Empty>
    );
  }
  if (!list) return <Skeleton className='h-96 w-full rounded-xl' />;
  if (list.length === 0 || !selected) return <SetupHint />;

  // Rule 22: percent change only where admissible; a series already published as a change has
  // no change view. Both views are available wherever the change is admissible.
  const canChange = !selected.publishedAsChange;
  const showChange = canChange && view === 'change';
  const asView = (points: { period: string; value: number | null }[]) =>
    showChange ? yearOnYear(points, selected.changeKind) : points;
  const pastByPeriod = new Map(
    asView(asOf ? (past.data?.observations ?? []) : []).map((o) => [o.period, o.value])
  );
  const chartData = asView(latest.data?.observations ?? [])
    .filter((o) => !shownFrom || o.period >= shownFrom)
    .map((o) => ({
      period: o.period,
      latest: o.value,
      asOf: pastByPeriod.get(o.period) ?? null
    }));
  const unit = changeUnit(selected.changeKind);
  const recent = (latest.data?.observations ?? []).slice(-12).toReversed();

  return (
    <div className='flex flex-col gap-4'>
      <DataChecks list={list} />
      <Card>
        <CardHeader className='flex flex-row flex-wrap items-start justify-between gap-3'>
          <div className='flex flex-col gap-1.5'>
            <CardTitle>Series</CardTitle>
            <CardDescription>
              {CYCLES.find((c) => c.value === cycle)?.hint} Every published vintage is stored, so
              any date can be replayed exactly as it was known then.
            </CardDescription>
          </div>
          <Tabs value={cycle} onValueChange={(v) => setCycle(v as CycleFilter)}>
            <TabsList>
              {CYCLES.map((c) => (
                <TabsTrigger key={c.value} value={c.value}>
                  {c.label}
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>
        </CardHeader>
        <CardContent className='px-0'>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className='pl-4'>Series</TableHead>
                <TableHead>Pillar</TableHead>
                <TableHead className='hidden lg:table-cell'>Cycle</TableHead>
                <TableHead className='text-right'>Latest period</TableHead>
                <TableHead className='text-right'>Change</TableHead>
                <TableHead className='hidden md:table-cell'>Released</TableHead>
                <TableHead className='hidden text-right sm:table-cell'>Weight</TableHead>
                <TableHead className='pr-4'>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(visible ?? []).map((s) => (
                <TableRow
                  key={s.id}
                  className={cn('cursor-pointer', s.id === selected.id && 'bg-muted/60')}
                  onClick={() => {
                    setSelectedId(s.id);
                    setPeriod(null);
                  }}
                >
                  <TableCell className='pl-4'>
                    <button
                      type='button'
                      className='text-left'
                      aria-pressed={s.id === selected.id}
                      title={officialTooltip(s)}
                    >
                      <span className='text-sm font-medium'>{s.name}</span>
                      <span className='text-muted-foreground block max-w-80 truncate text-xs'>
                        {s.explanation}
                      </span>
                      <span className='text-muted-foreground/80 block max-w-80 truncate text-xs'>
                        {s.sourceName}
                        {s.releaseName ? ` · ${s.releaseName}` : ''}
                      </span>
                    </button>
                    <div>
                      <DisclaimerBadge disclaimers={s.disclaimers} />
                    </div>
                  </TableCell>
                  <TableCell>
                    <Badge variant='outline' className='capitalize'>
                      {s.dimension}
                    </Badge>
                  </TableCell>
                  <TableCell className='text-muted-foreground hidden text-xs capitalize lg:table-cell'>
                    {s.cycle ?? '—'}
                  </TableCell>
                  <TableCell className='text-right font-mono text-xs tabular-nums'>
                    {s.lastPeriod ?? '—'}
                  </TableCell>
                  <TableCell className='text-right font-mono text-xs tabular-nums'>
                    <ChangeCell series={s} />
                  </TableCell>
                  <TableCell className='hidden font-mono text-xs tabular-nums md:table-cell'>
                    <span className='block'>{s.timeliness.latestSourceRelease ?? '—'}</span>
                    {s.timeliness.fredDelayDays > 0 && (
                      <span className='text-muted-foreground block'>
                        FRED ~{s.timeliness.latestFredRelease}
                      </span>
                    )}
                  </TableCell>
                  <TableCell className='hidden text-right font-mono text-xs tabular-nums sm:table-cell'>
                    {s.timeliness.weight.toFixed(2)}
                  </TableCell>
                  <TableCell className='pr-4'>
                    <StatusBadge series={s} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <div className='grid grid-cols-1 gap-4 xl:grid-cols-3'>
        <Card className='xl:col-span-2'>
          <CardHeader>
            <CardTitle title={officialTooltip(selected)}>{selected.name}</CardTitle>
            <CardDescription>
              {selected.units} · {selected.frequency} · {selected.seasonalAdjustment}
              <span className='block'>
                {selected.credit || `Source: ${selected.sourceName ?? 'unknown'}.`}{' '}
                {selected.creditUrl ? (
                  <>
                    (
                    <a
                      href={selected.creditUrl}
                      target='_blank'
                      rel='noreferrer'
                      className='underline'
                    >
                      {selected.creditUrl.replace('https://', '')}
                    </a>
                    ).{' '}
                  </>
                ) : null}
                {selected.licencePending ? (
                  <>
                    <span
                      className='rounded border border-red-500 px-1 text-xs font-medium text-red-500'
                      title={selected.licencePending}
                    >
                      License
                    </span>{' '}
                  </>
                ) : null}
                Latest period released {selected.timeliness.latestSourceRelease ?? '—'}
                {selected.timeliness.fredDelayDays > 0
                  ? ` by the source, about ${selected.timeliness.latestFredRelease} on FRED`
                  : ''}
                . {selected.freshness.reason}.
              </span>
              <span className='block'>
                Changes, comparisons and scores are calculated by QuFin from these figures.
              </span>
            </CardDescription>
          </CardHeader>
          <CardContent className='flex flex-col gap-4'>
            <DisclaimerBox series={[selected]} />
            <div className='flex flex-wrap items-end gap-3'>
              <div className='flex flex-col gap-1.5'>
                <Label>Show</Label>
                <Tabs
                  value={showChange ? 'change' : 'actual'}
                  onValueChange={(v) => setView(v as ChartView)}
                >
                  <TabsList>
                    <TabsTrigger value='actual'>Actual</TabsTrigger>
                    <TabsTrigger value='change' disabled={!canChange}>
                      Change over a year
                    </TabsTrigger>
                  </TabsList>
                </Tabs>
              </div>
              <div className='flex flex-col gap-1.5'>
                <Label htmlFor='macro-asof'>As published on</Label>
                <Input
                  id='macro-asof'
                  type='date'
                  className='w-44'
                  value={asOf}
                  onChange={(e) => setAsOf(e.target.value)}
                />
              </div>
              {asOf && (
                <Button variant='ghost' size='sm' onClick={() => setAsOf('')}>
                  Clear
                </Button>
              )}
              <p className='text-muted-foreground w-full text-xs'>
                {showChange
                  ? selected.changeKind === 'pct'
                    ? 'Percent change against the same date a year earlier.'
                    : `Change in points (${selected.units}) against the same date a year earlier.`
                  : `Actual values, ${selected.units}.`}
                {!canChange &&
                  ' This series is already published as a growth rate: no change view.'}
              </p>
              <p className='text-muted-foreground max-w-md text-xs'>
                Pick a date to overlay the data as it was published that day. Gaps and differences
                are later releases and revisions a backtest must not see.
              </p>
            </div>
            {latest.isPending ? (
              <Skeleton className='h-72 w-full' />
            ) : (
              <ChartContainer config={chartConfig} className='aspect-auto h-72 w-full'>
                <LineChart data={chartData} margin={{ left: 0, right: 8, top: 8 }}>
                  <CartesianGrid vertical={false} strokeDasharray='3 3' />
                  <XAxis
                    dataKey='period'
                    tickLine={false}
                    axisLine={false}
                    minTickGap={56}
                    tickFormatter={(v: string) => v.slice(0, 7)}
                  />
                  <YAxis
                    tickLine={false}
                    axisLine={false}
                    width={56}
                    domain={['auto', 'auto']}
                    tickFormatter={(v: number) =>
                      showChange ? `${fmt(v)}${unit === '%' ? '%' : ''}` : fmt(v)
                    }
                  />
                  <ChartTooltip content={<ChartTooltipContent indicator='line' />} />
                  {asOf && <ChartLegend content={<ChartLegendContent />} />}
                  <Line
                    dataKey='latest'
                    stroke='var(--color-latest)'
                    dot={false}
                    strokeWidth={2}
                    connectNulls
                  />
                  {asOf && (
                    <Line
                      dataKey='asOf'
                      stroke='var(--color-asOf)'
                      strokeDasharray='4 3'
                      dot={false}
                      strokeWidth={1.75}
                    />
                  )}
                </LineChart>
              </ChartContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Revisions</CardTitle>
            <CardDescription>
              {revisionPeriod
                ? `How the ${revisionPeriod} figure changed after its first print.`
                : 'Pick a period.'}
            </CardDescription>
          </CardHeader>
          <CardContent className='flex flex-col gap-4'>
            {revisions.data ? (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Published</TableHead>
                    <TableHead className='text-right'>Value</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {revisions.data.revisions.map((r, i) => (
                    <TableRow key={r.realtimeStart}>
                      <TableCell className='font-mono text-xs tabular-nums'>
                        {r.realtimeStart}
                        {i === 0 && <span className='text-muted-foreground ml-2'>first print</span>}
                        {r.realtimeEnd === null && (
                          <span className='text-muted-foreground ml-2'>current</span>
                        )}
                      </TableCell>
                      <TableCell className='text-right font-mono tabular-nums'>
                        {fmt(r.value)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            ) : (
              <Skeleton className='h-24 w-full' />
            )}
            <div>
              <h3 className='mb-1.5 text-sm font-medium'>Recent periods</h3>
              <div className='flex flex-wrap gap-1.5'>
                {recent.map((o) => (
                  <Button
                    key={o.period}
                    size='xs'
                    variant={o.period === revisionPeriod ? 'default' : 'outline'}
                    className='font-mono'
                    onClick={() => setPeriod(o.period)}
                  >
                    {o.period.slice(0, 7)}
                  </Button>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
