import { Suspense } from 'react';
import PageContainer from '@/components/layout/page-container';
import { CalendarView } from '@/features/calendar/components/calendar-view';

export const metadata = {
  title: 'Calendar'
};

export default function CalendarPage() {
  return (
    <PageContainer
      pageTitle='Economic calendar'
      pageDescription='Releases on your own clock. Figures appear as they arrive.'
    >
      <Suspense>
        <CalendarView />
      </Suspense>
    </PageContainer>
  );
}
