import { keepPreviousData, mutationOptions, queryOptions } from '@tanstack/react-query';
import {
  getAdminCoverage,
  getAdminJobs,
  getAdminStatus,
  getRefreshChecks,
  getRefreshTimetable,
  getRun,
  getRuns,
  startRefresh
} from './service';

const POLL_WHILE_RUNNING = 3_000;
const POLL_IDLE = 60_000;

export const adminQueries = {
  all: () => ['admin'] as const,
  /** Only asked for by staff: everyone else would get a 403. */
  status: (enabled: boolean) =>
    queryOptions({
      queryKey: [...adminQueries.all(), 'status'] as const,
      queryFn: () => getAdminStatus(),
      enabled,
      retry: false,
      staleTime: 30_000,
      refetchInterval: (query) => (query.state.data?.running ? POLL_WHILE_RUNNING : POLL_IDLE)
    }),
  coverage: (enabled: boolean) =>
    queryOptions({
      queryKey: [...adminQueries.all(), 'coverage'] as const,
      queryFn: () => getAdminCoverage(),
      enabled,
      retry: false,
      staleTime: 30_000
    }),
  timetable: (enabled: boolean) =>
    queryOptions({
      queryKey: [...adminQueries.all(), 'timetable'] as const,
      queryFn: () => getRefreshTimetable(),
      enabled,
      retry: false,
      staleTime: 30_000,
      refetchInterval: POLL_IDLE
    }),
  /** Read again after each look (`lookedAt`): between two looks nothing in it changes. */
  checks: (enabled: boolean, lookedAt: string | null) =>
    queryOptions({
      queryKey: [...adminQueries.all(), 'timetable', 'checks', lookedAt] as const,
      queryFn: () => getRefreshChecks(),
      enabled,
      retry: false,
      staleTime: 5 * 60_000,
      placeholderData: keepPreviousData
    }),
  runs: (trigger: string, status: string) =>
    queryOptions({
      queryKey: [...adminQueries.all(), 'runs', trigger, status] as const,
      queryFn: () => getRuns(trigger, status),
      retry: false,
      refetchInterval: POLL_IDLE,
      placeholderData: keepPreviousData
    }),
  run: (id: string) =>
    queryOptions({
      queryKey: [...adminQueries.all(), 'run', id] as const,
      queryFn: () => getRun(id),
      retry: false
    }),
  jobs: (enabled: boolean) =>
    queryOptions({
      queryKey: [...adminQueries.all(), 'jobs'] as const,
      queryFn: () => getAdminJobs(),
      enabled,
      retry: false
    })
};

export const adminMutations = {
  refresh: () => mutationOptions({ mutationFn: () => startRefresh() })
};
