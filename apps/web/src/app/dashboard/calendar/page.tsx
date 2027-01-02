import { Suspense } from 'react';
import PageContainer from '@/components/layout/page-container';
import { CalendarView } from '@/features/calendar/components/calendar-view';

export const metadata = {
  title: 'Economic calendar'
};

export default function CalendarPage() {
  return (
    <PageContainer
      pageTitle='Economic calendar'
      pageDescription='Release schedule for 87 economies, with previous and actual figures and publication times.'
    >
      <Suspense>
        <CalendarView />
      </Suspense>
    </PageContainer>
  );
}
