'use client';

import { useState } from 'react';
import { Icons } from '@/components/icons';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Popover, PopoverContent, PopoverTitle, PopoverTrigger } from '@/components/ui/popover';
import { cn } from '@/lib/utils';
import type { SeriesDisclaimer } from '../api/types';
import { DISCLAIMER_LABEL, disclaimerTooltip } from '../lib/disclaimers';

/** Marks a series that has something to know before using it. */
export function DisclaimerBadge({ disclaimers }: { disclaimers: SeriesDisclaimer[] }) {
  if (disclaimers.length === 0) return null;
  return (
    <Badge
      variant='outline'
      className='border-amber-500 text-amber-700 dark:text-amber-400'
      title={disclaimerTooltip(disclaimers)}
    >
      Disclaimer
    </Badge>
  );
}

/** The disclaimers in full, for every series on show that has one. */
export function DisclaimerBox({
  series
}: {
  series: { id: string; label?: string; disclaimers: SeriesDisclaimer[] }[];
}) {
  const shown = series.filter((s) => s.disclaimers.length > 0);
  if (shown.length === 0) return null;
  return (
    <Alert className='border-amber-500/60'>
      <AlertTitle>Disclaimer: read before using this data</AlertTitle>
      <AlertDescription>
        <div className='max-h-60 space-y-2 overflow-y-auto'>
          {shown.map((s) => (
            <div key={s.id}>
              {s.label && <p className='text-foreground font-medium'>{s.label}</p>}
              <ul className='list-disc pl-4'>
                {s.disclaimers.map((d) => (
                  <li key={`${d.kind}-${d.text}`}>
                    <span className='text-foreground font-medium'>{DISCLAIMER_LABEL[d.kind]}:</span>{' '}
                    {d.text}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </AlertDescription>
    </Alert>
  );
}

export const cautionCount = (n: number) => `${n} ${n === 1 ? 'caution' : 'cautions'}`;

function Notes({ items }: { items: SeriesDisclaimer[] }) {
  return (
    <ul className='list-disc space-y-1.5 pl-4 leading-relaxed'>
      {items.map((d) => (
        <li key={`${d.kind}-${d.text}`}>
          <span
            className={cn(
              'font-medium',
              d.kind === 'break' ? 'text-amber-600 dark:text-amber-400' : 'text-foreground'
            )}
          >
            {DISCLAIMER_LABEL[d.kind]}:
          </span>{' '}
          <span className='text-muted-foreground'>{d.text}</span>
        </li>
      ))}
    </ul>
  );
}

/** The warning mark beside one series: its own notes, on hover, tap or keyboard. */
export function SeriesCaution({
  countryName,
  items,
  compact = false
}: {
  countryName: string;
  items: SeriesDisclaimer[];
  compact?: boolean;
}) {
  if (items.length === 0) return null;
  const count = cautionCount(items.length);
  return (
    <Popover>
      <PopoverTrigger
        openOnHover
        delay={150}
        aria-label={`${items.length} data ${count.split(' ')[1]} for ${countryName}`}
        className='focus-visible:ring-ring inline-flex shrink-0 items-center gap-1 rounded p-0.5 align-middle text-amber-500 outline-none hover:text-amber-400 focus-visible:ring-2'
      >
        <Icons.warning className='size-3.5' />
        {compact ? null : <span className='text-xs'>{count}</span>}
      </PopoverTrigger>
      <PopoverContent align='start' className='max-h-80 w-[360px] max-w-[92vw] overflow-y-auto'>
        <PopoverTitle>
          {countryName} <span className='text-muted-foreground font-normal'>· {count}</span>
        </PopoverTitle>
        <Notes items={items} />
      </PopoverContent>
    </Popover>
  );
}

/** One line for the selected series that have caveats; their notes open below it. */
export function SelectedCautions({
  series
}: {
  series: { id: string; name: string; disclaimers: SeriesDisclaimer[] }[];
}) {
  const [open, setOpen] = useState(false);
  const shown = series.filter((s) => s.disclaimers.length > 0);
  if (shown.length === 0) return null;
  return (
    <div className='rounded-lg border border-amber-500/50 px-3 py-1.5 text-sm'>
      <div className='flex items-center gap-2'>
        <Icons.warning className='size-4 shrink-0 text-amber-500' />
        <span className={cn('min-w-0 flex-1', !open && 'truncate')}>
          {shown.length === 1 ? '1 selected series has' : `${shown.length} selected series have`}{' '}
          caveats: {shown.map((s) => s.name).join(', ')}
        </span>
        <Button size='sm' variant='ghost' aria-expanded={open} onClick={() => setOpen((v) => !v)}>
          {open ? 'Hide notes' : 'View notes'}
        </Button>
      </div>
      {open && (
        <div className='space-y-3 pt-2 pb-1'>
          {shown.map((s) => (
            <div key={s.id}>
              <p className='font-medium'>{s.name}</p>
              <Notes items={s.disclaimers} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
