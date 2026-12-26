'use client';

import { Badge } from '@/components/ui/badge';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow
} from '@/components/ui/table';
import type { SourceHealthRow } from '../../api/types';
import { formatAgo } from '../../lib/admin-status';

/** One row per supplier: its series, whether they are on time, and whether loading works. */
export function SourcesTab({ health }: { health: SourceHealthRow[] }) {
  const rows = health.toSorted(
    (a, b) =>
      Number(b.breakerTripped) - Number(a.breakerTripped) ||
      b.consecutiveFailures - a.consecutiveFailures ||
      b.late - a.late ||
      b.series - a.series
  );
  return (
    <div className='space-y-4'>
      <p className='text-muted-foreground text-sm'>
        {rows.length} suppliers, those with a problem first. A supplier that refuses QuFin is
        blocked until the owner clears it.
      </p>
      <div className='bg-card rounded-xl border px-2'>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Source</TableHead>
              <TableHead>State</TableHead>
              <TableHead className='hidden text-right sm:table-cell'>Series</TableHead>
              <TableHead className='text-right'>Late</TableHead>
              <TableHead className='hidden text-right sm:table-cell'>Last success</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((r) => (
              <TableRow key={r.source}>
                <TableCell className='font-medium uppercase'>{r.source}</TableCell>
                <TableCell className='whitespace-normal'>
                  {r.breakerTripped ? (
                    <span className='text-destructive'>Blocked: {r.blockedReason}</span>
                  ) : r.consecutiveFailures > 0 ? (
                    <Badge variant='destructive'>{r.consecutiveFailures} failed in a row</Badge>
                  ) : (
                    <Badge variant='secondary'>Working</Badge>
                  )}
                </TableCell>
                <TableCell className='hidden text-right tabular-nums sm:table-cell'>
                  {r.series}
                </TableCell>
                <TableCell className='text-right tabular-nums'>{r.late}</TableCell>
                <TableCell className='hidden text-right sm:table-cell'>
                  {r.lastSuccess ? formatAgo(r.lastSuccess) : 'no recent run'}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
