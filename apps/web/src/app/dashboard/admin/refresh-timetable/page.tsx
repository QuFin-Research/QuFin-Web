import { Suspense } from 'react';
import PageContainer from '@/components/layout/page-container';
import { RefreshTimetableView } from '@/features/admin/components/refresh-timetable/refresh-timetable-view';

export const metadata = {
  title: 'Refresh timetable'
};

export default function RefreshTimetablePage() {
  return (
    <PageContainer
      pageTitle='Refresh timetable'
      pageDescription='What QuFin checks next, for every series, release date and source on trial.'
    >
      <Suspense>
        <RefreshTimetableView />
      </Suspense>
    </PageContainer>
  );
}
