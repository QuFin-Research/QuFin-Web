'use client';

import { parseAsStringLiteral, useQueryState } from 'nuqs';
import { useQuery } from '@tanstack/react-query';
import { TimezoneToggle } from '@/components/timezone-toggle';
import { Skeleton } from '@/components/ui/skeleton';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { authQueries } from '@/features/auth/api/queries';
import { adminQueries } from '../../api/queries';
import { adminAvailable } from '../../api/service';
import { isStaff } from '../../lib/admin-status';
import { Message } from '../data-health/parts';
import { AllSeries, ComingChecks, StagingChecks } from './check-lists';
import { RunLog } from './run-log';
import { Figures, HowItWorks, RestartNote, StagingNote, Suppliers } from './sections';

const VIEWS = ['next', 'series', 'staging', 'suppliers', 'runs', 'how'] as const;
type View = (typeof VIEWS)[number];

const Loading = () => <Skeleton className='h-64 w-full rounded-xl' />;

/** What the automatic refresh checks next, for every series, supplier and source on trial. */
export function RefreshTimetableView() {
  const [view, setView] = useQueryState('view', parseAsStringLiteral(VIEWS).withDefault('next'));
  const { data: user, isPending } = useQuery(authQueries.me());
  const enabled = adminAvailable && isStaff(user?.role);
  const { data: timetable, error } = useQuery(adminQueries.timetable(enabled));
  const { data: list, error: listError } = useQuery(
    adminQueries.checks(enabled && timetable !== undefined, timetable?.lastLookAt ?? null)
  );

  if (!adminAvailable) {
    return (
      <Message title='No API connected'>
        Set NEXT_PUBLIC_API_URL to connect the admin views.
      </Message>
    );
  }
  if (isPending) return <Loading />;
  if (!enabled) {
    return (
      <Message title='Admins and data scientists only'>
        Your account does not have access to this page. Roles are set on the server.
      </Message>
    );
  }
  if (error) return <Message title='Could not load the timetable'>{error.message}</Message>;
  if (!timetable) return <Loading />;

  const series = list?.checks.filter((c) => !c.staged).length;
  const label: Record<View, string> = {
    next: 'Coming up',
    series: series === undefined ? 'All series' : `All series (${series.toLocaleString()})`,
    staging: `Staging (${timetable.staging.candidates})`,
    suppliers: `Suppliers (${timetable.sources.length})`,
    runs: 'Past runs',
    how: 'How it works'
  };
  const props = { checks: list?.checks ?? [], nextLook: timetable.nextLookAt };
  const needsList = view === 'next' || view === 'series' || view === 'staging';
  return (
    <div className='min-w-0 space-y-4'>
      {timetable.schedulerOutdated ? <RestartNote /> : null}
      <div className='flex justify-end'>
        <TimezoneToggle />
      </div>
      <Figures timetable={timetable} />
      <Tabs value={view} onValueChange={(next) => setView(next as View)}>
        <div className='max-w-full overflow-x-auto overflow-y-hidden [scrollbar-width:none]'>
          <TabsList>
            {VIEWS.map((v) => (
              <TabsTrigger key={v} value={v} className='sm:px-3'>
                {label[v]}
              </TabsTrigger>
            ))}
          </TabsList>
        </div>
        <TabsContent value={view} className='min-w-0 space-y-4 pt-2'>
          {view === 'staging' ? <StagingNote timetable={timetable} /> : null}
          {needsList && listError ? (
            <Message title='Could not load the checks'>{listError.message}</Message>
          ) : needsList && !list ? (
            <Loading />
          ) : view === 'next' ? (
            <ComingChecks {...props} />
          ) : view === 'series' ? (
            <AllSeries {...props} />
          ) : view === 'staging' ? (
            <StagingChecks {...props} />
          ) : view === 'suppliers' ? (
            <Suppliers timetable={timetable} />
          ) : view === 'runs' ? (
            <RunLog />
          ) : (
            <HowItWorks timetable={timetable} />
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
