'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useQuery } from '@tanstack/react-query';
import { toast } from 'sonner';
import { Icons } from '@/components/icons';
import { usePageAlerts } from '@/components/layout/page-alerts';
import { SAMPLE_SCOPE, SAMPLE_WARNING, useSamplePrices } from '@/components/sample-data';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { adminQueries } from '@/features/admin/api/queries';
import { adminAvailable } from '@/features/admin/api/service';
import type { AdminStatus } from '@/features/admin/api/types';
import {
  coverageLine,
  formatAgo,
  hasFailure,
  isStaff,
  needsAttention,
  scorecardBadge
} from '@/features/admin/lib/admin-status';
import { authQueries } from '@/features/auth/api/queries';

const TOAST_KEY = 'qufin-admin-status-toast';

/**
 * What admins and data scientists are told: how much data is missing and whether the scorecard is
 * being kept up to date. Nobody else gets it (the API answers 403 and this asks only for staff).
 */
function useOpsStatus() {
  const { data: user } = useQuery(authQueries.me());
  const enabled = adminAvailable && isStaff(user?.role);
  const { data: status } = useQuery(adminQueries.status(enabled));

  // One toast per browser session, so signing in shows it and navigating does not repeat it.
  const attention = status ? needsAttention(status) : false;
  useEffect(() => {
    if (!status || !attention) return;
    try {
      if (sessionStorage.getItem(TOAST_KEY)) return;
      sessionStorage.setItem(TOAST_KEY, '1');
    } catch {
      // Storage blocked: show the header notice only.
      return;
    }
    toast.warning(status.alerts[0]?.title ?? coverageLine(status.coverage), {
      description: `Scorecard: ${scorecardBadge(status.scorecard.state).label.toLowerCase()}.`
    });
  }, [status, attention]);

  return { staff: enabled, status: enabled ? status : undefined };
}

function OpsHealth({ status, onOpen }: { status: AdminStatus; onOpen: () => void }) {
  return (
    <div className='space-y-3'>
      <p className={`font-medium ${hasFailure(status) ? 'text-destructive' : ''}`}>
        Scorecard: {scorecardBadge(status.scorecard.state).label.toLowerCase()}
        {status.running ? ' · refresh running' : ''}
      </p>
      {status.alerts.length > 0 && (
        <ul className='list-disc space-y-1 pl-4'>
          {status.alerts.map((a) => (
            <li key={a.title} className='break-words'>
              <span className='font-medium'>{a.title}.</span> {a.detail}
            </li>
          ))}
        </ul>
      )}
      <p className='text-muted-foreground'>
        {coverageLine(status.coverage)} {status.scorecard.reason} Last refresh:{' '}
        {status.lastRun
          ? `${status.lastRun.status} ${formatAgo(status.lastRun.startedAt)}`
          : 'never'}
        .
      </p>
      <Button
        variant='outline'
        size='sm'
        nativeButton={false}
        onClick={onOpen}
        render={<Link href='/dashboard/admin/data-health' aria-label='Open data health' />}
      >
        Open data health
        <Icons.arrowRight />
      </Button>
    </div>
  );
}

function Notices() {
  const { staff, status } = useOpsStatus();
  const sample = useSamplePrices();
  const [open, setOpen] = useState(false);
  const page = usePageAlerts((s) => s.notices);
  const count = (status?.alerts.length ?? 0) + page.length;
  const scope = (
    <div className='space-y-2'>
      {sample && <p className='text-destructive font-medium'>{SAMPLE_WARNING}</p>}
      <p className='text-muted-foreground'>
        {sample ? SAMPLE_SCOPE : 'Prices and signals are live data.'}
      </p>
    </div>
  );
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        render={
          <Button
            variant='outline'
            size='sm'
            aria-label={`System status and data notices (${count} alerts)`}
          />
        }
      >
        {count > 0 ? (
          <Icons.warning className='text-destructive' />
        ) : (
          <Icons.info className='text-muted-foreground' />
        )}
        <span className='hidden sm:inline'>{count > 0 ? 'Alerts' : 'Status'}</span>
        {count > 0 && <Badge variant='secondary'>{count}</Badge>}
      </PopoverTrigger>
      <PopoverContent
        align='end'
        className='max-h-[80vh] w-[420px] max-w-[92vw] overflow-y-auto p-3'
      >
        {page.length > 0 && (
          <ul className='space-y-1'>
            {page.map((n) => (
              <li key={n.title} className='break-words'>
                <span className='text-destructive font-medium'>{n.title}.</span>{' '}
                {n.detail.length < 200 ? (
                  n.detail
                ) : (
                  <details>
                    <summary className='text-muted-foreground cursor-pointer'>
                      Show the list
                    </summary>
                    {n.detail}
                  </details>
                )}
              </li>
            ))}
          </ul>
        )}
        {staff ? (
          <Tabs defaultValue='ops'>
            <TabsList className='w-full'>
              <TabsTrigger value='ops'>Ops health ({status?.alerts.length ?? 0})</TabsTrigger>
              <TabsTrigger value='scope'>Data scope</TabsTrigger>
            </TabsList>
            <TabsContent value='ops'>
              {status ? (
                <OpsHealth status={status} onOpen={() => setOpen(false)} />
              ) : (
                <p className='text-muted-foreground'>Loading status…</p>
              )}
            </TabsContent>
            <TabsContent value='scope'>{scope}</TabsContent>
          </Tabs>
        ) : (
          scope
        )}
      </PopoverContent>
    </Popover>
  );
}

/** Every warning and data notice, one click away in the header. A new page starts it closed. */
export function StatusPopover() {
  return <Notices key={usePathname()} />;
}
