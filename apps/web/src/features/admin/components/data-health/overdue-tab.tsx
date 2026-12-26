'use client';

import { Badge } from '@/components/ui/badge';
import { FRESHNESS_LABEL } from '@/lib/data-quality';
import type { LateSeries } from '../../api/types';
import { groupBy } from '../../lib/coverage';
import { Nothing } from './parts';

/** Series past their release or under review: left out of every score until they are current. */
export function OverdueTab({ late, total }: { late: LateSeries[]; total: number }) {
  if (late.length === 0) return <Nothing>Every series is on schedule.</Nothing>;
  const sources = [...groupBy(late, (s) => s.source)].toSorted(
    (a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0])
  );
  return (
    <div className='space-y-4'>
      <p className='text-muted-foreground text-sm'>
        {late.length} of {total.toLocaleString()} series are late. They are left out of every score
        until the source publishes.
      </p>
      <div className='bg-card divide-y rounded-xl border px-4'>
        {sources.map(([source, rows]) => (
          <section key={source} className='py-3'>
            <h3 className='mb-1 text-sm font-medium uppercase'>
              {source} ({rows.length})
            </h3>
            <ul>
              {rows.map((s) => (
                <li
                  key={s.seriesId}
                  className='grid gap-x-6 gap-y-1 py-2 text-sm md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]'
                >
                  <div className='min-w-0'>
                    <div className='break-words'>
                      {s.country}
                      {s.indicator ? `: ${s.indicator}` : ''}
                    </div>
                    <div className='text-muted-foreground font-mono text-xs break-all'>
                      {s.seriesId}
                    </div>
                  </div>
                  <div className='flex min-w-0 flex-wrap items-start gap-2'>
                    <Badge variant='destructive'>{FRESHNESS_LABEL[s.status]}</Badge>
                    <span className='text-muted-foreground min-w-0 flex-1 basis-48 break-words'>
                      {s.reason}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
