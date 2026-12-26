'use client';

import { useMemo } from 'react';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger
} from '@/components/ui/accordion';
import { Badge } from '@/components/ui/badge';
import { NativeSelect, NativeSelectOption } from '@/components/ui/native-select';
import {
  filterCells,
  groupBy,
  heldShare,
  tally,
  TIMING_LABEL,
  TIMINGS,
  topicLabel,
  type Cell
} from '../../lib/coverage';
import {
  Choice,
  CoverageBar,
  Nothing,
  ScopeChoice,
  SearchBox,
  TimingBadge,
  useHealthView
} from './parts';

const missingOf = (cells: Cell[]) => cells.filter((c) => c.state === 'missing');
const lateOf = (cells: Cell[]) => cells.filter((c) => c.state === 'late');

function Names({ title, names }: { title: string; names: string[] }) {
  if (names.length === 0) return null;
  return (
    <div className='min-w-0'>
      <h4 className='text-muted-foreground mb-1.5 text-xs font-medium'>
        {title} ({names.length})
      </h4>
      <ul className='space-y-1'>
        {names
          .toSorted((a, b) => a.localeCompare(b))
          .map((name) => (
            <li key={name} className='text-sm break-words'>
              {name}
            </li>
          ))}
      </ul>
    </div>
  );
}

/** What one country lacks, or which countries lack one indicator. */
function Details({ cells, by }: { cells: Cell[]; by: 'country' | 'indicator' }) {
  const missing = missingOf(cells);
  const late = lateOf(cells);
  if (missing.length + late.length === 0) {
    return <p className='text-muted-foreground text-sm'>Nothing is missing here.</p>;
  }
  const name = (c: Cell) => (by === 'country' ? c.indicator.indicator : c.country.country);
  return (
    <div className='grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4'>
      {by === 'country' ? (
        TIMINGS.map((t) => (
          <Names
            key={t}
            title={`${TIMING_LABEL[t]}, missing`}
            names={missing.filter((c) => c.indicator.timing === t).map(name)}
          />
        ))
      ) : (
        <>
          <Names title='Main currencies' names={missing.filter((c) => c.country.main).map(name)} />
          <Names title='Other economies' names={missing.filter((c) => !c.country.main).map(name)} />
        </>
      )}
      <Names title='Overdue or not loaded' names={late.map(name)} />
    </div>
  );
}

export function MissingTab({ cells }: { cells: Cell[] }) {
  const [view, setView] = useHealthView();
  const { scope, timing, topic, q, by } = view;
  const topics = useMemo(
    () => [...new Set(cells.map((c) => c.indicator.topic))].toSorted(),
    [cells]
  );
  const shown = useMemo(
    () => filterCells(cells, { scope, timing, topic, search: q }),
    [cells, scope, timing, topic, q]
  );
  const groups = useMemo(
    () =>
      [...groupBy(shown, (c) => (by === 'country' ? c.country.iso3 : c.indicator.concept))]
        .map(([id, group]) => ({ id, group, count: tally(group) }))
        .toSorted((a, b) => b.count.missing - a.count.missing),
    [shown, by]
  );
  const total = tally(shown);
  return (
    <div className='space-y-4'>
      <div className='flex flex-wrap items-center gap-2'>
        <Choice
          label='List by'
          value={by}
          onChange={(value) => setView({ by: value })}
          options={[
            { value: 'country', label: 'By country' },
            { value: 'indicator', label: 'By indicator' }
          ]}
        />
        <ScopeChoice />
        <NativeSelect
          aria-label='Timing'
          value={timing}
          onChange={(e) => setView({ timing: e.target.value as typeof timing })}
        >
          <NativeSelectOption value='all'>All timings</NativeSelectOption>
          {TIMINGS.map((t) => (
            <NativeSelectOption key={t} value={t}>
              {TIMING_LABEL[t]}
            </NativeSelectOption>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label='Topic'
          value={topic}
          onChange={(e) => setView({ topic: e.target.value })}
        >
          <NativeSelectOption value='all'>All topics</NativeSelectOption>
          {topics.map((t) => (
            <NativeSelectOption key={t} value={t}>
              {topicLabel(t)}
            </NativeSelectOption>
          ))}
        </NativeSelect>
        <SearchBox placeholder='Find a country or indicator' />
      </div>
      <p className='text-muted-foreground text-sm' aria-live='polite'>
        {total.missing.toLocaleString()} missing, {total.late} overdue or not loaded,{' '}
        {total.held.toLocaleString()} held, in {groups.length}{' '}
        {by === 'country'
          ? groups.length === 1
            ? 'economy'
            : 'economies'
          : groups.length === 1
            ? 'indicator'
            : 'indicators'}
        . Open one to see what is missing.
      </p>
      {groups.length === 0 ? (
        <Nothing>No match. Clear the search or the filters.</Nothing>
      ) : (
        <Accordion multiple className='bg-card rounded-xl border px-4'>
          {groups.map(({ id, group, count }) => {
            const first = group[0]!;
            return (
              <AccordionItem key={id} value={id}>
                <AccordionTrigger className='items-center gap-3 hover:no-underline'>
                  <span className='flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-1.5'>
                    <span className='flex min-w-0 flex-1 basis-48 flex-wrap items-center gap-2'>
                      {by === 'country' ? first.country.country : first.indicator.indicator}
                      {by === 'country' && first.country.main ? (
                        <Badge variant='secondary'>Main</Badge>
                      ) : null}
                      {by === 'indicator' ? <TimingBadge timing={first.indicator.timing} /> : null}
                    </span>
                    {by === 'country' && timing === 'all' ? (
                      <span className='flex flex-wrap gap-1'>
                        {TIMINGS.map((t) => (
                          <TimingBadge
                            key={t}
                            timing={t}
                            count={missingOf(group).filter((c) => c.indicator.timing === t).length}
                          />
                        ))}
                      </span>
                    ) : null}
                    <span className='flex w-44 items-center gap-2 text-xs font-normal tabular-nums'>
                      <CoverageBar count={count} className='flex-1' />
                      {count.missing} missing
                      <span className='sr-only'>, {heldShare(count)}% held</span>
                    </span>
                  </span>
                </AccordionTrigger>
                <AccordionContent>
                  <Details cells={group} by={by} />
                </AccordionContent>
              </AccordionItem>
            );
          })}
        </Accordion>
      )}
    </div>
  );
}
