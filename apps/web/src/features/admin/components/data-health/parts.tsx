'use client';

import { parseAsString, parseAsStringLiteral, useQueryStates } from 'nuqs';
import { Badge } from '@/components/ui/badge';
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from '@/components/ui/empty';
import { Input } from '@/components/ui/input';
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group';
import { cn } from '@/lib/utils';
import type { Timing } from '../../api/types';
import { heldShare, TIMING_LABEL, type Tally } from '../../lib/coverage';

export const TABS = ['overview', 'missing', 'history', 'overdue', 'sources'] as const;
export type TabId = (typeof TABS)[number];

/** What is chosen on the page lives in the address, so a view can be reloaded or shared. */
export const useHealthView = () =>
  useQueryStates(
    {
      tab: parseAsStringLiteral(TABS).withDefault('overview'),
      scope: parseAsStringLiteral(['all', 'main'] as const).withDefault('all'),
      timing: parseAsStringLiteral([
        'all',
        'leading',
        'coincident',
        'lagging'
      ] as const).withDefault('all'),
      topic: parseAsString.withDefault('all'),
      by: parseAsStringLiteral(['country', 'indicator'] as const).withDefault('country'),
      notes: parseAsStringLiteral(['all', 'open', 'proxies'] as const).withDefault('all'),
      q: parseAsString.withDefault('')
    },
    { history: 'replace' }
  );

const TIMING_TONE: Record<Timing, string> = {
  leading: 'border-sky-500/40 text-sky-700 dark:text-sky-300',
  coincident: 'border-violet-500/40 text-violet-700 dark:text-violet-300',
  lagging: 'border-amber-500/40 text-amber-700 dark:text-amber-300'
};

export function TimingBadge({ timing, count }: { timing: Timing; count?: number }) {
  return (
    <Badge variant='outline' className={cn('tabular-nums', TIMING_TONE[timing])}>
      {TIMING_LABEL[timing]}
      {count === undefined ? null : ` ${count}`}
    </Badge>
  );
}

/** Held, overdue and missing as one bar. The numbers stand beside it, never in colour alone. */
export function CoverageBar({ count, className }: { count: Tally; className?: string }) {
  const total = Math.max(1, count.held + count.late + count.missing);
  return (
    <div
      role='img'
      aria-label={`${heldShare(count)}% held, ${count.late} overdue, ${count.missing} missing`}
      className={cn('bg-muted flex h-2 overflow-hidden rounded-full', className)}
    >
      <div className='bg-primary' style={{ width: `${(100 * count.held) / total}%` }} />
      <div className='bg-amber-500' style={{ width: `${(100 * count.late) / total}%` }} />
    </div>
  );
}

export function Choice<T extends string>({
  label,
  value,
  options,
  onChange
}: {
  label: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
}) {
  return (
    <ToggleGroup
      aria-label={label}
      variant='outline'
      size='sm'
      spacing={0}
      value={[value]}
      onValueChange={(next) => {
        const chosen = options.find((o) => o.value === next[0]);
        if (chosen) onChange(chosen.value); // pressing the chosen one again keeps it
      }}
    >
      {options.map((o) => (
        <ToggleGroupItem key={o.value} value={o.value}>
          {o.label}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  );
}

export function ScopeChoice() {
  const [view, setView] = useHealthView();
  return (
    <Choice
      label='Economies'
      value={view.scope}
      onChange={(scope) => setView({ scope })}
      options={[
        { value: 'all', label: 'All 87 economies' },
        { value: 'main', label: '20 main currencies' }
      ]}
    />
  );
}

export function SearchBox({ placeholder }: { placeholder: string }) {
  const [view, setView] = useHealthView();
  return (
    <Input
      type='search'
      aria-label={placeholder}
      placeholder={placeholder}
      value={view.q}
      onChange={(e) => setView({ q: e.target.value })}
      className='h-8 w-full sm:w-64'
    />
  );
}

export function Message({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Empty className='border'>
      <EmptyHeader>
        <EmptyTitle>{title}</EmptyTitle>
        <EmptyDescription>{children}</EmptyDescription>
      </EmptyHeader>
    </Empty>
  );
}

export function Nothing({ children }: { children: React.ReactNode }) {
  return (
    <p className='text-muted-foreground rounded-lg border border-dashed p-6 text-center text-sm'>
      {children}
    </p>
  );
}
