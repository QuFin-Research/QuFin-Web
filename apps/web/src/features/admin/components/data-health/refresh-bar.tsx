'use client';

import Link from 'next/link';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { IconRefresh } from '@tabler/icons-react';
import { toast } from 'sonner';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible';
import { Progress } from '@/components/ui/progress';
import { Spinner } from '@/components/ui/spinner';
import type { Role } from '@/features/auth/api/types';
import { adminMutations, adminQueries } from '../../api/queries';
import type { AdminStatus, JobRun, RefreshTimetable, StepStatus } from '../../api/types';
import { formatAgo, refreshButton, scorecardBadge, stepProgress } from '../../lib/admin-status';
import { TimezoneToggle } from '@/components/timezone-toggle';
import { useTimezoneMode } from '@/hooks/use-timezone-mode';
import { lastRunLine, nextLookLine } from '../../lib/timetable';

const STEP_TONE: Record<StepStatus, 'secondary' | 'outline' | 'destructive'> = {
  pending: 'outline',
  running: 'outline',
  ok: 'secondary',
  overdue: 'outline',
  failed: 'destructive',
  degraded: 'destructive',
  skipped: 'outline'
};

function Steps({ run }: { run: JobRun }) {
  if (run.steps.length === 0) {
    return (
      <p className='text-muted-foreground text-sm'>Nothing was due: no series needed loading.</p>
    );
  }
  return (
    <ul className='divide-y text-sm'>
      {run.steps.map((step, i) => (
        <li key={`${step.command}-${i}`} className='flex flex-wrap items-center gap-2 py-1.5'>
          <span className='w-32 font-medium'>{step.source}</span>
          <Badge variant={STEP_TONE[step.status]}>{step.status}</Badge>
          <span className='text-muted-foreground min-w-0 flex-1 text-xs break-words'>
            {step.detail}
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Stays at the top while the page scrolls: how fresh the data is, and the button to refresh it. */
export function RefreshBar({
  status,
  role,
  timetable
}: {
  status: AdminStatus;
  role: Role | undefined;
  timetable: RefreshTimetable | undefined;
}) {
  const queryClient = useQueryClient();
  const refresh = useMutation({
    ...adminMutations.refresh(),
    onSuccess: () => toast.success('Refresh started'),
    onError: (e) => toast.error(e.message),
    onSettled: () => queryClient.invalidateQueries({ queryKey: adminQueries.all() })
  });
  const button = refreshButton(role, status, refresh.isPending);
  const badge = scorecardBadge(status.scorecard.state);
  const { tzMode } = useTimezoneMode();
  const run = status.lastRun;
  const { done, total } = stepProgress(run);
  const busy = status.running || refresh.isPending;
  return (
    <Collapsible className='bg-card z-10 rounded-xl border p-3 shadow-sm md:sticky md:top-14'>
      <div className='flex flex-wrap items-center gap-x-4 gap-y-2'>
        <div className='min-w-0 flex-1 basis-56 text-sm'>
          <div className='flex flex-wrap items-center gap-2'>
            <span className='font-medium'>
              Data loaded {formatAgo(status.scorecard.dataLoadedAt)}
            </span>
            <Badge variant={badge.tone}>Scorecard: {badge.label.toLowerCase()}</Badge>
          </div>
          <div className='text-muted-foreground flex flex-wrap items-center gap-x-2 text-xs'>
            {run ? (
              <span>
                {run.status === 'running'
                  ? `Refresh running, ${done} of ${total} steps, started ${formatAgo(run.startedAt)}`
                  : `Last refresh ${run.status} ${formatAgo(run.finishedAt ?? run.startedAt)}`}{' '}
                by {run.requestedBy}
              </span>
            ) : (
              <span>No refresh has been run yet.</span>
            )}
            {run ? (
              <CollapsibleTrigger className='hover:text-foreground underline underline-offset-4'>
                Steps
              </CollapsibleTrigger>
            ) : null}
          </div>
          {timetable ? (
            <div className='text-muted-foreground mt-0.5 flex flex-wrap items-center gap-x-2 text-xs'>
              <span>
                {nextLookLine(timetable, undefined, tzMode)} {lastRunLine(timetable)}
              </span>
              <Link
                href='/dashboard/admin/refresh-timetable'
                className='hover:text-foreground underline underline-offset-4'
              >
                Refresh timetable
              </Link>
            </div>
          ) : null}
          {run?.error && !status.running ? (
            <p className='text-destructive mt-0.5 text-xs'>{run.error}</p>
          ) : null}
        </div>
        <div className='flex flex-wrap items-center gap-3'>
          <TimezoneToggle />
          {button.hint && !busy ? (
            <span className='text-muted-foreground text-xs'>{button.hint}</span>
          ) : null}
          <Button disabled={button.disabled} onClick={() => refresh.mutate()}>
            {busy ? <Spinner className='size-4' /> : <IconRefresh className='size-4' />}
            {button.label}
          </Button>
        </div>
      </div>
      {status.running && total > 0 ? (
        <Progress
          aria-label='Refresh progress'
          value={(100 * done) / total}
          className='mt-2 block'
        />
      ) : null}
      {run ? (
        <CollapsibleContent className='mt-2 max-h-72 overflow-y-auto border-t pt-2'>
          <Steps run={run} />
        </CollapsibleContent>
      ) : null}
    </Collapsible>
  );
}
