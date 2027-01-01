'use client';

import { parseAsStringLiteral, useQueryStates } from 'nuqs';
import { Fragment, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Button } from '@/components/ui/button';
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
import { adminQueries } from '../../api/queries';
import type { RunDetail, RunSummary } from '../../api/types';
import { formatTook, sortRuns } from '../../lib/run-log';
import { formatWhen } from '../../lib/timetable';
import { Nothing } from '../data-health/parts';

const FILTERS = {
  trigger: parseAsStringLiteral(['all', 'scheduler', 'button']).withDefault('all'),
  status: parseAsStringLiteral([
    'all',
    'failed',
    'succeeded',
    'running',
    'interrupted'
  ]).withDefault('all'),
  sort: parseAsStringLiteral(['newest', 'longest']).withDefault('newest')
};

const count = (n: number | null) => (n === null ? '–' : n.toLocaleString());
const bad = (status: string) => status === 'failed' || status === 'interrupted';

function Choice<T extends string>({
  value,
  options,
  onChange
}: {
  value: T;
  options: readonly (readonly [T, string])[];
  onChange: (next: T) => void;
}) {
  return (
    <div className='flex flex-wrap gap-1'>
      {options.map(([key, label]) => (
        <Button
          key={key}
          size='sm'
          variant={key === value ? 'secondary' : 'ghost'}
          aria-pressed={key === value}
          onClick={() => onChange(key)}
        >
          {label}
        </Button>
      ))}
    </div>
  );
}

function Detail({ detail }: { detail: RunDetail }) {
  return (
    <div className='space-y-3 py-2'>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Supplier</TableHead>
            <TableHead className='text-right'>Series</TableHead>
            <TableHead className='text-right'>Requests</TableHead>
            <TableHead className='text-right'>Failed</TableHead>
            <TableHead className='text-right'>Tried again</TableHead>
            <TableHead className='text-right'>Typical / slow (ms)</TableHead>
            <TableHead>Outcome</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {detail.suppliers.map((s) => (
            <TableRow key={s.source}>
              <TableCell className='font-medium'>{s.source}</TableCell>
              <TableCell className='text-right tabular-nums'>{s.series}</TableCell>
              <TableCell className='text-right tabular-nums'>{count(s.requests)}</TableCell>
              <TableCell className='text-right tabular-nums'>{count(s.failedRequests)}</TableCell>
              <TableCell className='text-right tabular-nums'>{count(s.retries)}</TableCell>
              <TableCell className='text-right tabular-nums'>
                {s.p50Ms === null ? '–' : `${count(s.p50Ms)} / ${count(s.p95Ms)}`}
              </TableCell>
              <TableCell className='max-w-96 text-xs whitespace-normal'>
                <span className={cn(bad(s.status) && 'text-destructive')}>{s.status}</span>
                {s.detail ? <span className='text-muted-foreground'>. {s.detail}</span> : null}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      {detail.asks.length > 0 ? (
        <div>
          <p className='text-sm font-medium'>Failed or asked more than once</p>
          <ul className='text-muted-foreground mt-1 max-h-72 overflow-y-auto text-xs'>
            {detail.asks.map((a, i) => (
              <li key={i} className='flex flex-wrap gap-x-3 py-0.5 tabular-nums'>
                <span className='w-20'>{a.source}</span>
                <span>try {a.attempt}</span>
                <span className={cn((a.status < 200 || a.status >= 400) && 'text-destructive')}>
                  {a.status === 0 ? 'no answer' : a.status}
                </span>
                <span>{a.ms === null ? '' : `${a.ms.toLocaleString()} ms`}</span>
                <span className='min-w-0 break-all'>{a.what}</span>
              </li>
            ))}
          </ul>
          {detail.asksLeftOut > 0 ? (
            <p className='text-muted-foreground text-xs'>{detail.asksLeftOut} more not shown.</p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function OpenRun({ id }: { id: string }) {
  const { data, error } = useQuery(adminQueries.run(id));
  if (error) return <p className='text-destructive py-2 text-sm'>{error.message}</p>;
  if (!data) return <p className='text-muted-foreground py-2 text-sm'>Loading…</p>;
  return <Detail detail={data} />;
}

function Row({ run, open, onToggle }: { run: RunSummary; open: boolean; onToggle: () => void }) {
  return (
    <TableRow>
      <TableCell>
        <button
          type='button'
          aria-expanded={open}
          onClick={onToggle}
          className='underline underline-offset-4'
        >
          {formatWhen(run.startedAt)}
        </button>
      </TableCell>
      <TableCell>{run.trigger === 'button' ? run.requestedBy : 'scheduler'}</TableCell>
      <TableCell className='text-right tabular-nums'>{formatTook(run.seconds)}</TableCell>
      <TableCell className={cn(bad(run.status) && 'text-destructive')}>
        {run.status}
        {run.failedSteps > 0 ? ` (${run.failedSteps} of ${run.steps} steps)` : ''}
      </TableCell>
      <TableCell className='text-right tabular-nums'>{count(run.requests)}</TableCell>
      <TableCell className='text-right tabular-nums'>{run.series}</TableCell>
      <TableCell className='text-right tabular-nums'>{count(run.failedRequests)}</TableCell>
      <TableCell className='text-right tabular-nums'>{count(run.retries)}</TableCell>
    </TableRow>
  );
}

/** Every recent refresh run: what it sent, how long it took, and each supplier's part. */
export function RunLog() {
  const [filters, setFilters] = useQueryStates(FILTERS);
  const [open, setOpen] = useState<string | null>(null);
  const { data, error } = useQuery(adminQueries.runs(filters.trigger, filters.status));
  const runs = data ? sortRuns(data, filters.sort) : [];
  const requests = runs.reduce((sum, r) => sum + (r.requests ?? 0), 0);
  return (
    <Card>
      <CardHeader>
        <CardTitle>Runs</CardTitle>
        <CardDescription>
          {data
            ? `${runs.length} runs, ${requests.toLocaleString()} requests counted. Open a run by its time.`
            : 'The latest refresh runs.'}
        </CardDescription>
        <div className='flex flex-wrap gap-x-4 gap-y-1'>
          <Choice
            value={filters.trigger}
            options={[
              ['all', 'Any trigger'],
              ['scheduler', 'Scheduler'],
              ['button', 'Button']
            ]}
            onChange={(trigger) => setFilters({ trigger })}
          />
          <Choice
            value={filters.status}
            options={[
              ['all', 'Any outcome'],
              ['failed', 'Failed'],
              ['interrupted', 'Interrupted'],
              ['running', 'Running'],
              ['succeeded', 'Succeeded']
            ]}
            onChange={(status) => setFilters({ status })}
          />
          <Choice
            value={filters.sort}
            options={[
              ['newest', 'Newest first'],
              ['longest', 'Longest first']
            ]}
            onChange={(sort) => setFilters({ sort })}
          />
        </div>
      </CardHeader>
      <CardContent>
        {error ? (
          <p className='text-destructive text-sm'>{error.message}</p>
        ) : !data ? (
          <p className='text-muted-foreground text-sm'>Loading…</p>
        ) : runs.length === 0 ? (
          <Nothing>No run matches.</Nothing>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Started</TableHead>
                <TableHead>Trigger</TableHead>
                <TableHead className='text-right'>Took</TableHead>
                <TableHead>Outcome</TableHead>
                <TableHead className='text-right'>Requests</TableHead>
                <TableHead className='text-right'>Series</TableHead>
                <TableHead className='text-right'>Failed</TableHead>
                <TableHead className='text-right'>Tried again</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {runs.map((run) => (
                <Fragment key={run.id}>
                  <Row
                    run={run}
                    open={open === run.id}
                    onToggle={() => setOpen(open === run.id ? null : run.id)}
                  />
                  {open === run.id ? (
                    <TableRow>
                      <TableCell colSpan={8} className='bg-muted/40'>
                        <OpenRun id={run.id} />
                      </TableCell>
                    </TableRow>
                  ) : null}
                </Fragment>
              ))}
            </TableBody>
          </Table>
        )}
        <p className='text-muted-foreground mt-3 text-xs'>
          A dash marks a run from before each request was recorded (1 January 2027), or older than
          the 30 days requests are kept. A look that finds nothing due starts no run.
        </p>
      </CardContent>
    </Card>
  );
}
