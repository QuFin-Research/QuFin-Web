import PageContainer from "@/components/layout/page-container";
import { DataSourcesView } from "@/features/macro/components/data-sources-view";

export const metadata = {
  title: "Data sources",
};

export default function DataSourcesPage() {
  return (
    <PageContainer
      pageTitle="Data sources"
      pageDescription="Every publisher behind the figures, with the credit it asks for and a link to its data."
    >
      <DataSourcesView />
    </PageContainer>
  );
}
