'use client';

import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow
} from '@/components/ui/table';
import { cn } from '@/lib/utils';
import type {
  ContactOutcome,
  RefreshTimetable,
  RunContacts,
  RunSource,
  SourceTimetable
} from '../../api/types';
import { formatAgo } from '../../lib/admin-status';
import { dayLabels, formatWhen, isStaging, mechanism, runLine } from '../../lib/timetable';
import { Nothing } from './parts';

const OUTCOME: Record<ContactOutcome, { label: string; tone: string }> = {
  contacted: {
    label: 'contacted',
    tone: 'border-emerald-600/40 text-emerald-700 dark:text-emerald-300'
  },
  not_contacted: { label: 'no request sent', tone: 'text-muted-foreground' },
  skipped: {
    label: 'skipped',
    tone: 'border-amber-500/40 text-amber-700 dark:text-amber-300'
  },
  unknown: {
    label: 'contact not recorded',
    tone: 'text-muted-foreground border-dashed'
  }
};

const plural = (n: number, word: string) => `${n.toLocaleString()} ${word}${n === 1 ? '' : 's'}`;

function Figure({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div className='bg-card rounded-xl border p-4'>
      <div className='text-muted-foreground text-xs'>{label}</div>
      <div className='mt-1 text-xl font-semibold tabular-nums'>{value}</div>
      <div className='text-muted-foreground mt-1 text-xs'>{note}</div>
    </div>
  );
}

function Figures({ timetable: t }: { timetable: RefreshTimetable }) {
  const next = t.sources.filter((s) => s.atNextLook > 0);
  const series = next.reduce((sum, s) => sum + s.atNextLook, 0);
  const run = t.runs[0];
  const stopped = {
    running: 'Running now',
    late: 'Stopped',
    never: 'Never run',
    waiting: ''
  };
  return (
    <div className='grid gap-3 sm:grid-cols-3'>
      <Figure
        label='Next look'
        value={t.nextLookAt ? formatWhen(t.nextLookAt) : stopped[t.state] || 'Unknown'}
        note={`Last look ${formatAgo(t.lastLookAt)}.`}
      />
      <Figure
        label={t.nextLookAt ? 'It will ask' : 'Due now'}
        value={next.length > 0 ? plural(next.length, 'supplier') : 'No supplier'}
        note={`${
          next.length > 0
            ? `${series} series: ${next.map((s) => s.source.toUpperCase()).join(', ')}.`
            : 'Nothing is due by then.'
        }${t.staging.toAsk > 0 ? ` Staging will also ask for ${plural(t.staging.toAsk, 'candidate')}.` : ''}`}
      />
      <Figure
        label='Last run'
        value={run ? formatWhen(run.startedAt) : 'None yet'}
        note={
          run ? `By ${run.requestedBy}: ${runLine(run, t.sources.length)}.` : 'No run recorded.'
        }
      />
    </div>
  );
}

function StagingNote({ timetable: t }: { timetable: RefreshTimetable }) {
  const { candidates, loadedToday, toAsk, notLoaded } = t.staging;
  if (candidates === 0) return null;
  const missing = Object.entries(notLoaded).map(([s, n]) => `${s.toUpperCase()} ${n}`);
  return (
    <Card className={cn(missing.length > 0 && toAsk === 0 && 'border-amber-500/50')}>
      <CardHeader>
        <CardTitle>Staging: sources on trial</CardTitle>
        <CardDescription>
          {plural(candidates, 'candidate')} compared with the source in use. They are never shown as
          data and never scored.
        </CardDescription>
      </CardHeader>
      <CardContent className='text-sm'>
        {loadedToday} of {candidates} loaded today (UTC).{' '}
        {missing.length > 0 ? `Not loaded today: ${missing.join(', ')}. ` : ''}
        {toAsk > 0 ? `${toAsk} will be asked at the next look. ` : ''}
        Each is asked once a day, whether it loads or not, and again only at a release time.
      </CardContent>
    </Card>
  );
}

function NextAsk({ row, look }: { row: SourceTimetable; look: string | null }) {
  if (row.state !== 'ready') {
    return (
      <span className='text-destructive whitespace-normal'>
        {row.state === 'blocked' ? 'Blocked' : 'Not asked'}: {row.stateReason}
      </span>
    );
  }
  if (!row.nextAskAt) return <span className='text-muted-foreground'>No date known</span>;
  if (row.atNextLook > 0 && look) {
    // Due already: a series is asked at a look, not between two.
    return (
      <>
        {formatWhen(look)}
        <Badge variant='secondary' className='ml-2'>
          next look
        </Badge>
      </>
    );
  }
  return <>{formatWhen(row.nextAskAt, row.nextAskExact)}</>;
}

function LastContact({ row }: { row: SourceTimetable }) {
  if (row.lastContactAt) {
    const sent = row.lastContactRequests;
    return (
      <>
        {formatWhen(row.lastContactAt)}
        <span className='text-muted-foreground block text-xs'>
          {sent === null ? 'requests not counted' : plural(sent, 'request')}
        </span>
      </>
    );
  }
  return (
    <span className='text-muted-foreground'>
      Not by a refresh
      <span className='block text-xs'>
        {row.lastLoadedAt ? `data loaded ${formatWhen(row.lastLoadedAt)}` : 'last load unknown'}
      </span>
    </span>
  );
}

function Suppliers({ timetable: t }: { timetable: RefreshTimetable }) {
  const days = dayLabels(t.today);
  const most = Math.max(1, ...t.sources.flatMap((s) => s.nextDays));
  if (t.sources.length === 0) return <Nothing>No series is stored yet.</Nothing>;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Who is asked when</CardTitle>
        <CardDescription>
          {plural(t.sources.length, 'supplier')}, the next to be asked first. The day columns count
          the series whose next ask falls on that day (UTC). Times are on your clock; where only a
          day is shown, the publisher&apos;s hour is not known.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Supplier</TableHead>
              <TableHead>Next asked</TableHead>
              {days.map((d) => (
                <TableHead key={d} className='hidden px-1 text-center text-xs lg:table-cell'>
                  {d}
                </TableHead>
              ))}
              <TableHead>Last contacted</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {t.sources.map((row) => (
              <TableRow key={row.source}>
                <TableCell>
                  <span className='font-medium uppercase'>{row.source.replace('_', ' ')}</span>
                  <span className='text-muted-foreground block text-xs tabular-nums'>
                    {row.series.toLocaleString()} series
                    {row.overdue > 0 ? `, ${row.overdue} overdue` : ''}
                    {row.held > 0 ? `, ${row.held} held` : ''}
                  </span>
                </TableCell>
                <TableCell className='tabular-nums'>
                  <NextAsk row={row} look={t.nextLookAt} />
                </TableCell>
                {row.nextDays.map((n, i) => (
                  <TableCell key={days[i]} className='hidden px-1 lg:table-cell'>
                    <div className='relative mx-auto flex h-7 w-12 items-center justify-center overflow-hidden rounded-md text-xs tabular-nums'>
                      {n > 0 ? (
                        <div
                          className='bg-primary absolute inset-0'
                          style={{ opacity: 0.12 + 0.28 * Math.sqrt(n / most) }}
                        />
                      ) : null}
                      <span className={cn('relative', n === 0 && 'text-muted-foreground/50')}>
                        {n === 0 ? '·' : n}
                      </span>
                    </div>
                  </TableCell>
                ))}
                <TableCell className='tabular-nums'>
                  <LastContact row={row} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}

function SourceChip({ step }: { step: RunSource }) {
  const { label, tone } = OUTCOME[step.outcome];
  const sent = step.requests ? `, ${plural(step.requests, 'request')}` : '';
  return (
    <Badge variant='outline' className={cn('font-normal', tone)} title={step.detail}>
      <span className='font-medium uppercase'>{step.source.replace('_', ' ')}</span> {label}
      {sent}
    </Badge>
  );
}

function RunRow({ run, suppliers }: { run: RunContacts; suppliers: number }) {
  const bad = run.status === 'failed' || run.status === 'interrupted';
  const steps = run.sources.toSorted((a, b) => Number(isStaging(a)) - Number(isStaging(b)));
  return (
    <li className='grid gap-2 py-3 sm:grid-cols-[9rem_1fr]'>
      <div className='text-sm'>
        <div className='font-medium tabular-nums'>{formatWhen(run.startedAt)}</div>
        <div className='text-muted-foreground text-xs break-all'>{run.requestedBy}</div>
      </div>
      <div className='min-w-0 space-y-1.5'>
        <p className='text-muted-foreground text-xs'>
          {bad ? <span className='text-destructive'>Run {run.status}. </span> : null}
          {runLine(run, suppliers).replace(/^c/, 'C')}.
        </p>
        <div className='flex flex-wrap gap-1.5'>
          {steps.map((s, i) => (
            <SourceChip key={`${s.source}-${i}`} step={s} />
          ))}
        </div>
      </div>
    </li>
  );
}

/** How the refresh works, who is asked when, and what each run really did. */
export function TimetableTab({ timetable }: { timetable: RefreshTimetable }) {
  return (
    <div className='space-y-4'>
      {timetable.schedulerOutdated ? (
        <p className='rounded-xl border border-amber-500/50 p-4 text-sm'>
          <span className='font-medium'>The scheduler needs a restart.</span>{' '}
          <span className='text-muted-foreground'>
            It started before the last change to the series list, so it does not ask for the newest
            series, although they are counted below. Stop the Windows task &ldquo;QuFin data
            refresh&rdquo;, end any &ldquo;refresh --watch&rdquo; program still running, then start
            the task again.
          </span>
        </p>
      ) : null}
      <Figures timetable={timetable} />
      <Card>
        <CardHeader>
          <CardTitle>How the refresh works</CardTitle>
        </CardHeader>
        <CardContent>
          <dl className='grid gap-x-8 gap-y-4 sm:grid-cols-2 xl:grid-cols-3'>
            {mechanism(timetable.policy).map((m) => (
              <div key={m.title}>
                <dt className='text-sm font-medium'>{m.title}</dt>
                <dd className='text-muted-foreground mt-0.5 text-sm'>{m.text}</dd>
              </div>
            ))}
          </dl>
        </CardContent>
      </Card>
      <StagingNote timetable={timetable} />
      <Suppliers timetable={timetable} />
      <Card>
        <CardHeader>
          <CardTitle>What the last runs did</CardTitle>
          <CardDescription>
            A look that finds nothing due starts no run, so it is not listed.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {timetable.runs.length === 0 ? (
            <Nothing>No refresh has been run yet.</Nothing>
          ) : (
            <ul className='divide-y'>
              {timetable.runs.map((run) => (
                <RunRow key={run.id} run={run} suppliers={timetable.sources.length} />
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
      <p className='text-muted-foreground text-xs'>
        Last contact covers refresh runs
        {timetable.runsReadSince ? ` since ${formatWhen(timetable.runsReadSince)}` : ''}, not loads
        made by hand or the daily check. &ldquo;Requests not counted&rdquo; marks a run from before
        QuFin counted them: the contact is judged by what it loaded, and the time is when the run
        started.
      </p>
    </div>
  );
}
