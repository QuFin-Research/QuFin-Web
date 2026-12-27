'use client';

import { useMemo } from 'react';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger
} from '@/components/ui/accordion';
import { Badge } from '@/components/ui/badge';
import type { CoverageSummary, HistoryLimit, ProxySeries } from '../../api/types';
import { byCountry, yearsShort } from '../../lib/coverage';
import { Choice, Nothing, ScopeChoice, SearchBox, useHealthView } from './parts';

const isOpen = (row: HistoryLimit) => row.reasonOpen || row.openDecision !== '';

function Row({
  title,
  id,
  side,
  children
}: {
  title: string;
  id: string;
  side: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <li className='grid gap-x-6 gap-y-1 py-3 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]'>
      <div className='min-w-0'>
        <div className='font-medium'>{title}</div>
        <div className='text-muted-foreground font-mono text-xs break-all'>{id}</div>
        <div className='mt-1 flex flex-wrap items-center gap-2 text-xs'>{side}</div>
      </div>
      <div className='text-muted-foreground min-w-0 break-words'>{children}</div>
    </li>
  );
}

function HistoryRow({ row }: { row: HistoryLimit }) {
  const short = yearsShort(row.firstPeriod);
  return (
    <Row
      title={row.indicator}
      id={row.seriesId}
      side={
        <>
          <span className='tabular-nums'>
            {row.firstPeriod.slice(0, 4)} to {row.lastPeriod.slice(0, 4)}
          </span>
          {short > 0 ? <Badge variant='outline'>{short} years after 1990</Badge> : null}
          {isOpen(row) ? <Badge variant='destructive'>Reason unknown</Badge> : null}
        </>
      }
    >
      {row.openDecision ? <p className='text-foreground font-medium'>{row.openDecision}</p> : null}
      {row.reason}
    </Row>
  );
}

function ProxyRow({ row }: { row: ProxySeries }) {
  return (
    <Row
      title={row.indicator}
      id={row.seriesId}
      side={
        <>
          <Badge variant={row.quality === 'WEAK_PROXY' ? 'destructive' : 'outline'}>
            {row.quality === 'WEAK_PROXY' ? 'Weak' : 'Close'}
          </Badge>
          {row.standsFor && row.standsFor !== row.indicator ? (
            <span>for {row.standsFor}</span>
          ) : null}
        </>
      }
    >
      {row.reason}
    </Row>
  );
}

export function HistoryTab({ coverage }: { coverage: CoverageSummary }) {
  const [view, setView] = useHealthView();
  const main = useMemo(
    () => new Set(coverage.byCountry.filter((c) => c.main).map((c) => c.iso3)),
    [coverage]
  );
  const proxies = view.notes === 'proxies';
  const groups = useMemo(() => {
    const wanted = view.q.trim().toLowerCase();
    const rows: (HistoryLimit | ProxySeries)[] = proxies
      ? coverage.proxies
      : coverage.historyLimits.filter((r) => view.notes === 'all' || isOpen(r));
    return byCountry(
      rows.filter(
        (r) =>
          (view.scope === 'all' || main.has(r.iso3)) &&
          `${r.country} ${r.indicator} ${r.seriesId}`.toLowerCase().includes(wanted)
      )
    );
  }, [coverage, main, proxies, view.notes, view.q, view.scope]);
  const count = groups.reduce((sum, g) => sum + g.rows.length, 0);
  return (
    <div className='space-y-4'>
      <div className='flex flex-wrap items-center gap-2'>
        <Choice
          label='Show'
          value={view.notes}
          onChange={(notes) => setView({ notes })}
          options={[
            { value: 'all', label: 'Short history' },
            { value: 'open', label: 'Reason unknown' },
            { value: 'proxies', label: 'Stand-ins' }
          ]}
        />
        <ScopeChoice />
        <SearchBox placeholder='Find a country or series' />
      </div>
      <p className='text-muted-foreground text-sm' aria-live='polite'>
        {count} series in {groups.length} {groups.length === 1 ? 'economy' : 'economies'}.{' '}
        {proxies
          ? 'Each stands in for an indicator without being the same measure. Weak ones are never compared across countries; close ones only when you opt in.'
          : 'Their history starts after 1990 or has a hole. Open a country to see each one and why.'}
      </p>
      {groups.length === 0 ? (
        <Nothing>No match. Clear the search or the filters.</Nothing>
      ) : (
        <Accordion multiple className='bg-card rounded-xl border px-4'>
          {groups.map(({ iso3, country, rows }) => {
            const open = rows.filter((r) => 'reasonOpen' in r && isOpen(r)).length;
            const weak = rows.filter((r) => 'quality' in r && r.quality === 'WEAK_PROXY').length;
            return (
              <AccordionItem key={iso3} value={iso3}>
                <AccordionTrigger className='items-center gap-3 hover:no-underline'>
                  <span className='flex min-w-0 flex-1 flex-wrap items-center gap-2'>
                    <span className='min-w-0 flex-1 basis-32'>{country}</span>
                    {open > 0 ? <Badge variant='outline'>{open} reason unknown</Badge> : null}
                    {weak > 0 ? <Badge variant='outline'>{weak} weak</Badge> : null}
                    <span className='text-muted-foreground w-16 text-right text-xs font-normal tabular-nums'>
                      {rows.length} series
                    </span>
                  </span>
                </AccordionTrigger>
                <AccordionContent>
                  <ul className='divide-y'>
                    {rows.map((row) =>
                      'quality' in row ? (
                        <ProxyRow key={`${row.seriesId} ${row.standsFor}`} row={row} />
                      ) : (
                        <HistoryRow key={row.seriesId} row={row} />
                      )
                    )}
                  </ul>
                </AccordionContent>
              </AccordionItem>
            );
          })}
        </Accordion>
      )}
    </div>
  );
}
