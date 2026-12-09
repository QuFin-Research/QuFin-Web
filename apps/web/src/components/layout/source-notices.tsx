/** Notices that the BEA and Census Bureau API terms require wherever their data is shown. */
export function SourceNotices() {
  return (
    <footer className="text-muted-foreground border-t px-4 py-3 text-xs">
      <p>
        This product uses the Bureau of Economic Analysis (BEA) Data API but is
        not endorsed or certified by BEA. This product uses the Census Bureau
        Data API but is not endorsed or certified by the Census Bureau.
      </p>
    </footer>
  );
}
