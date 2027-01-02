'use client';

import { useState } from 'react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible';
import { Input } from '@/components/ui/input';
import { NativeSelect } from '@/components/ui/native-select';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow
} from '@/components/ui/table';
import { isLate } from '@/features/calendar/lib/calendar';
import { cn } from '@/lib/utils';
import type { CheckReason, ScheduledCheck } from '../../api/types';
import { formatAgo } from '../../lib/admin-status';
import {
  checkTime,
  comingSlots,
  countdown,
  filterChecks,
  periodLabel,
  REASON,
  type Kind,
  type Slot
} from '../../lib/checks';
import { groupBy } from '../../lib/coverage';
import { useWhen } from '../../lib/use-when';
import { Nothing } from '../data-health/parts';

const PAGE = 50;
const SLOTS = 12;

const TONE: Record<CheckReason, string> = {
  release: 'border-emerald-600/40 text-emerald-700 dark:text-emerald-300',
  scheduled: 'text-muted-foreground',
  retry: 'border-sky-500/40 text-sky-700 dark:text-sky-300',
  overdue: 'border-amber-500/40 text-amber-700 dark:text-amber-300',
  daily: 'border-violet-500/40 text-violet-700 dark:text-violet-300',
  held: 'text-muted-foreground border-dashed',
  stopped: 'border-destructive/40 text-destructive'
};

const supplier = (source: string) => source.replace('_', ' ').toUpperCase();

/** The publisher’s minute or day as the calendar shows it; a day no publisher gave is marked as
 * our estimate, and a notice stands beside the day, not in its place. */
function Release({ check }: { check: ScheduledCheck }) {
  const when = useWhen();
  const { releaseAt, releaseDate, releaseEstimated, releasePeriod } = check;
  const [now] = useState(() => new Date());
  if (!releaseAt && !releaseDate)
    return <span className='text-muted-foreground'>{check.releaseNote ?? 'No date known'}</span>;
  // The calendar’s own test, so a release is late on both pages or on neither.
  const late = isLate(
    { status: 'scheduled', scheduleStatus: 'confirmed', releaseAt, localDate: releaseDate ?? '' },
    now
  );
  return (
    <>
      {releaseAt ? when(releaseAt) : when(`${releaseDate}T00:00:00Z`, false)}
      <span className='text-muted-foreground block text-xs'>
        {late ? 'late, ' : ''}
        {releaseEstimated
          ? 'our estimate, date not published'
          : releaseAt
            ? 'publisher’s hour'
            : 'publisher’s day'}
        {releasePeriod ? `, ${periodLabel(releasePeriod, check.frequency)} data` : ''}
        {check.releaseNote ? <span className='block'>{check.releaseNote}</span> : null}
      </span>
    </>
  );
}

function SlotRow({ slot, first }: { slot: Slot; first: boolean }) {
  const when = useWhen();
  const suppliers = [...groupBy(slot.series, (c) => c.source)].toSorted(
    (a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0])
  );
  const all = [...slot.series, ...slot.staged];
  return (
    <li className={cn('p-4', first && 'bg-primary/5')}>
      <Collapsible>
        <div className='grid grid-cols-1 gap-x-6 gap-y-2 sm:grid-cols-[11rem_1fr_auto]'>
          <div>
            <div className='flex items-center gap-2 font-medium tabular-nums'>
              {when(slot.at)}
              {first ? <Badge>Next</Badge> : null}
            </div>
            <div className='text-muted-foreground text-xs'>{countdown(slot.at)}</div>
          </div>
          <div className='flex min-w-0 flex-wrap items-start gap-1.5'>
            {suppliers.map(([source, rows]) => (
              <Badge key={source} variant='outline' className='font-normal'>
                <span className='font-medium'>{supplier(source)}</span> {rows.length}
              </Badge>
            ))}
            {slot.staged.length > 0 ? (
              <Badge variant='outline' className={cn('font-normal', TONE.daily)}>
                <span className='font-medium'>Staging check</span> {slot.staged.length}
              </Badge>
            ) : null}
          </div>
          <CollapsibleTrigger className='text-muted-foreground hover:text-foreground self-start text-xs underline underline-offset-4'>
            {all.length.toLocaleString()} {all.length === 1 ? 'check' : 'checks'}
          </CollapsibleTrigger>
        </div>
        <CollapsibleContent>
          <ul className='mt-3 max-h-80 divide-y overflow-y-auto border-t text-sm'>
            {all.map((c) => (
              <li key={c.seriesId} className='flex flex-wrap items-baseline gap-x-3 py-1.5'>
                <span className='w-24 shrink-0 text-xs font-medium'>{supplier(c.source)}</span>
                <span className='min-w-0 flex-1 basis-48 break-words'>{c.title}</span>
                <span className='text-muted-foreground text-xs'>{REASON[c.why].label}</span>
              </li>
            ))}
          </ul>
        </CollapsibleContent>
      </Collapsible>
    </li>
  );
}

/** The coming week, moment by moment: who is asked, and for how many series. */
export function ComingChecks({
  checks,
  nextLook
}: {
  checks: ScheduledCheck[];
  nextLook: string | null;
}) {
  const [shown, setShown] = useState(SLOTS);
  const slots = comingSlots(checks, nextLook);
  if (slots.length === 0) return <Nothing>Nothing is planned for the next seven days.</Nothing>;
  return (
    <div className='space-y-3'>
      <p className='text-muted-foreground text-sm'>
        The next seven days on your clock. The number beside a supplier is how many series it is
        asked for. Each series is shown at its next check only: one that is not published by then is
        asked again.
      </p>
      <ol className='bg-card divide-y overflow-hidden rounded-xl border'>
        {slots.slice(0, shown).map((slot, i) => (
          <SlotRow key={slot.at} slot={slot} first={i === 0} />
        ))}
      </ol>
      {slots.length > shown ? (
        <Button variant='outline' onClick={() => setShown(shown + 2 * SLOTS)}>
          Show later checks ({slots.length - shown})
        </Button>
      ) : null}
    </div>
  );
}

function CheckTable({
  rows,
  nextLook,
  staging = false
}: {
  rows: ScheduledCheck[];
  nextLook: string | null;
  staging?: boolean;
}) {
  const when = useWhen();
  const [shown, setShown] = useState(PAGE);
  if (rows.length === 0) return <Nothing>No series matches.</Nothing>;
  return (
    <div className='space-y-3'>
      <div className='bg-card rounded-xl border'>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{staging ? 'Source on trial' : 'Series'}</TableHead>
              <TableHead>Supplier</TableHead>
              <TableHead>Next check</TableHead>
              <TableHead>Next release</TableHead>
              <TableHead>Why</TableHead>
              <TableHead>Last asked</TableHead>
              <TableHead>{staging ? 'Last loaded' : 'Data up to'}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.slice(0, shown).map((c) => {
              const at = checkTime(c, nextLook);
              return (
                <TableRow key={c.seriesId} className='align-top'>
                  <TableCell className='max-w-md min-w-56 whitespace-normal'>
                    <span className='break-words'>{c.title}</span>
                    <span className='text-muted-foreground block font-mono text-xs break-all'>
                      {c.country} · {c.seriesId}
                    </span>
                    {staging ? (
                      <span className='text-muted-foreground block text-xs break-all'>
                        {c.serves ? `compared with ${c.serves}` : 'fills a gap'}
                      </span>
                    ) : null}
                  </TableCell>
                  <TableCell className='font-medium'>{supplier(c.source)}</TableCell>
                  <TableCell className='tabular-nums'>
                    {at ? when(at) : 'Not planned'}
                    <span className='text-muted-foreground block text-xs'>
                      {at ? countdown(at) : ''}
                    </span>
                  </TableCell>
                  <TableCell className='tabular-nums'>
                    <Release check={c} />
                  </TableCell>
                  <TableCell>
                    <Badge
                      variant='outline'
                      className={cn('font-normal', TONE[c.why])}
                      title={c.whyDetail || REASON[c.why].text}
                    >
                      {REASON[c.why].label}
                    </Badge>
                  </TableCell>
                  <TableCell className='text-muted-foreground tabular-nums'>
                    {c.lastAskedAt ? when(c.lastAskedAt) : 'Not by a refresh'}
                  </TableCell>
                  <TableCell className='text-muted-foreground tabular-nums'>
                    {staging
                      ? formatAgo(c.lastLoadedAt)
                      : c.lastPeriod
                        ? periodLabel(c.lastPeriod, c.frequency)
                        : ''}
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>
      <div className='text-muted-foreground flex items-center gap-3 text-sm'>
        <span>
          {Math.min(shown, rows.length).toLocaleString()} of {rows.length.toLocaleString()}
        </span>
        {rows.length > shown ? (
          <Button variant='outline' size='sm' onClick={() => setShown(shown + 4 * PAGE)}>
            Show more
          </Button>
        ) : null}
      </div>
    </div>
  );
}

const KINDS: CheckReason[] = ['release', 'scheduled', 'retry', 'overdue', 'held', 'stopped'];

/** Every served series with its next check and its next release, the next one first. */
export function AllSeries({
  checks,
  nextLook
}: {
  checks: ScheduledCheck[];
  nextLook: string | null;
}) {
  const [filter, setFilter] = useState<{ q: string; source: string; kind: Kind }>({
    q: '',
    source: 'all',
    kind: 'all'
  });
  const served = checks.filter((c) => !c.staged);
  const sources = [...new Set(served.map((c) => c.source))].toSorted();
  const count = (kind: CheckReason) => served.filter((c) => c.why === kind).length;
  const rows = filterChecks(served, filter);
  return (
    <div className='space-y-3'>
      <div className='flex flex-wrap items-center gap-2'>
        <Input
          type='search'
          aria-label='Search series'
          placeholder='Search series, country or supplier'
          value={filter.q}
          onChange={(e) => setFilter({ ...filter, q: e.target.value })}
          className='h-8 w-full sm:w-72'
        />
        <NativeSelect
          aria-label='Supplier'
          value={filter.source}
          onChange={(e) => setFilter({ ...filter, source: e.target.value })}
        >
          <option value='all'>All suppliers</option>
          {sources.map((s) => (
            <option key={s} value={s}>
              {supplier(s)}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label='Reason'
          value={filter.kind}
          onChange={(e) => setFilter({ ...filter, kind: e.target.value as Kind })}
        >
          <option value='all'>Every reason</option>
          {KINDS.filter((k) => count(k) > 0).map((k) => (
            <option key={k} value={k}>
              {REASON[k].label} ({count(k).toLocaleString()})
            </option>
          ))}
        </NativeSelect>
      </div>
      <CheckTable
        key={`${filter.q}|${filter.source}|${filter.kind}`}
        rows={rows}
        nextLook={nextLook}
      />
    </div>
  );
}

/** The sources on trial, one by one. */
export function StagingChecks({
  checks,
  nextLook
}: {
  checks: ScheduledCheck[];
  nextLook: string | null;
}) {
  const rows = checks.filter((c) => c.staged);
  if (rows.length === 0) return <Nothing>No source is on trial.</Nothing>;
  return <CheckTable rows={rows} nextLook={nextLook} staging />;
}
