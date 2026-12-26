import { Suspense } from 'react';
import PageContainer from '@/components/layout/page-container';
import { DataHealthView } from '@/features/admin/components/data-health/data-health-view';

export const metadata = {
  title: 'Data health'
};

export default function DataHealthPage() {
  return (
    <PageContainer
      pageTitle='Data health'
      pageDescription='What QuFin holds, what is missing, and what to collect next.'
    >
      <Suspense>
        <DataHealthView />
      </Suspense>
    </PageContainer>
  );
}
