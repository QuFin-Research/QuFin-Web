// ============================================================
// Admin Service — coverage, scorecard freshness and the refresh button
// ============================================================
//   GET  /v1/admin/status | /coverage | /timetable | /timetable/checks | /jobs | /jobs/{id}
//   GET  /v1/admin/runs | /runs/{id}
//       (admin or data scientist)
//   POST /v1/admin/jobs/refresh                              (admin only)
//
// The API decides who may call these (roles come from its settings); the web app only hides
// what a user cannot use.
// ============================================================

import { apiClient, isApiConfigured } from '@/lib/api-client';
import type {
  AdminStatus,
  CoverageSummary,
  JobRun,
  RefreshChecks,
  RefreshTimetable,
  RunDetail,
  RunSummary
} from './types';

export const adminAvailable = isApiConfigured;

export const getAdminStatus = () => apiClient<AdminStatus>('/v1/admin/status');
export const getAdminCoverage = () => apiClient<CoverageSummary>('/v1/admin/coverage');
export const getRefreshTimetable = () => apiClient<RefreshTimetable>('/v1/admin/timetable');
export const getRefreshChecks = () => apiClient<RefreshChecks>('/v1/admin/timetable/checks');
export const getAdminJobs = () => apiClient<JobRun[]>('/v1/admin/jobs?limit=5');

export const getRuns = (trigger: string, status: string) => {
  const query = new URLSearchParams({ limit: '100' });
  if (trigger !== 'all') query.set('trigger', trigger);
  if (status !== 'all') query.set('status', status);
  return apiClient<RunSummary[]>(`/v1/admin/runs?${query}`);
};
export const getRun = (id: string) =>
  apiClient<RunDetail>(`/v1/admin/runs/${encodeURIComponent(id)}`);

/** An empty JSON body: the API requires one, so a cross-site form cannot start a run. */
export const startRefresh = () =>
  apiClient<JobRun>('/v1/admin/jobs/refresh', { method: 'POST', body: '{}' });
