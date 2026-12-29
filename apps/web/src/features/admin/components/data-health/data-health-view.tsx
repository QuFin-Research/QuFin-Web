'use client';

import { useEffect, useMemo, useRef } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from '@/components/ui/empty';
import { Skeleton } from '@/components/ui/skeleton';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { authQueries } from '@/features/auth/api/queries';
import { macroQueries } from '@/features/macro/api/queries';
import { adminQueries } from '../../api/queries';
import { adminAvailable } from '../../api/service';
import { isStaff } from '../../lib/admin-status';
import { buildCells } from '../../lib/coverage';
import { HistoryTab } from './history-tab';
import { MissingTab } from './missing-tab';
import { OverdueTab } from './overdue-tab';
import { OverviewTab } from './overview-tab';
import { TABS, useHealthView, type TabId } from './parts';
import { RefreshBar } from './refresh-bar';
import { SourcesTab } from './sources-tab';
import { TimetableTab } from './timetable-tab';

function Message({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Empty className='border'>
      <EmptyHeader>
        <EmptyTitle>{title}</EmptyTitle>
        <EmptyDescription>{children}</EmptyDescription>
      </EmptyHeader>
    </Empty>
  );
}

const Loading = () => <Skeleton className='h-64 w-full rounded-xl' />;

export function DataHealthView() {
  const queryClient = useQueryClient();
  const [view, setView] = useHealthView();
  const { data: user, isPending: userPending } = useQuery(authQueries.me());
  const enabled = adminAvailable && isStaff(user?.role);
  const { data: status, error: statusError } = useQuery(adminQueries.status(enabled));
  const { data: coverage, error } = useQuery(adminQueries.coverage(enabled));
  const { data: timetable, error: timetableError } = useQuery(adminQueries.timetable(enabled));
  const cells = useMemo(() => (coverage ? buildCells(coverage) : []), [coverage]);

  // When a run finishes, every number may have changed: read them again.
  const wasRunning = useRef(false);
  const running = status?.running ?? false;
  useEffect(() => {
    if (wasRunning.current && !running) {
      void queryClient.invalidateQueries({
        queryKey: [...adminQueries.all(), 'coverage']
      });
      void queryClient.invalidateQueries({
        queryKey: [...adminQueries.all(), 'timetable']
      });
      void queryClient.invalidateQueries({ queryKey: macroQueries.all() });
    }
    wasRunning.current = running;
  }, [running, queryClient]);

  if (!adminAvailable) {
    return (
      <Message title='No API connected'>
        Set NEXT_PUBLIC_API_URL to connect the admin views.
      </Message>
    );
  }
  if (userPending) return <Loading />;
  if (!enabled) {
    return (
      <Message title='Admins and data scientists only'>
        Your account does not have access to this page. Roles are set on the server.
      </Message>
    );
  }
  const label: Record<TabId, string> = {
    overview: 'Overview',
    timetable: 'Timetable',
    missing: 'Missing',
    history: 'History',
    overdue: coverage ? `Overdue (${coverage.lateSeries.length})` : 'Overdue',
    sources: 'Sources'
  };
  return (
    <div className='min-w-0 space-y-4'>
      {status ? (
        <RefreshBar
          status={status}
          role={user?.role}
          timetable={timetable}
          onOpenTimetable={() => setView({ tab: 'timetable', q: '' })}
        />
      ) : statusError ? (
        <Message title='Could not load the refresh status'>{statusError.message}</Message>
      ) : (
        <Skeleton className='h-16 w-full rounded-xl' />
      )}
      <Tabs value={view.tab} onValueChange={(tab) => setView({ tab: tab as TabId, q: '' })}>
        <div className='max-w-full overflow-x-auto overflow-y-hidden [scrollbar-width:none]'>
          <TabsList>
            {TABS.map((tab) => (
              <TabsTrigger key={tab} value={tab} className='sm:px-3'>
                {label[tab]}
              </TabsTrigger>
            ))}
          </TabsList>
        </div>
        <TabsContent value={view.tab} className='min-w-0 pt-2'>
          {view.tab === 'timetable' ? (
            timetable ? (
              <TimetableTab timetable={timetable} />
            ) : timetableError ? (
              <Message title='Could not load the timetable'>{timetableError.message}</Message>
            ) : (
              <Loading />
            )
          ) : error ? (
            <Message title='Could not load this view'>{error.message}</Message>
          ) : !coverage ? (
            <Loading />
          ) : view.tab === 'overview' ? (
            <OverviewTab coverage={coverage} alerts={status?.alerts ?? []} cells={cells} />
          ) : view.tab === 'missing' ? (
            <MissingTab cells={cells} />
          ) : view.tab === 'history' ? (
            <HistoryTab coverage={coverage} />
          ) : view.tab === 'overdue' ? (
            <OverdueTab
              late={coverage.lateSeries}
              total={coverage.sourceHealth.reduce((sum, s) => sum + s.series, 0)}
            />
          ) : (
            <SourcesTab health={coverage.sourceHealth} />
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
