import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import type { SeriesDisclaimer } from '../api/types';
import { DISCLAIMER_LABEL, disclaimerTooltip } from '../lib/disclaimers';

/** Marks a series that has something to know before using it. */
export function DisclaimerBadge({ disclaimers }: { disclaimers: SeriesDisclaimer[] }) {
  if (disclaimers.length === 0) return null;
  return (
    <Badge
      variant='outline'
      className='border-amber-500 text-amber-700 dark:text-amber-400'
      title={disclaimerTooltip(disclaimers)}
    >
      Disclaimer
    </Badge>
  );
}

/** The disclaimers in full, for every series on show that has one. */
export function DisclaimerBox({
  series
}: {
  series: { id: string; label?: string; disclaimers: SeriesDisclaimer[] }[];
}) {
  const shown = series.filter((s) => s.disclaimers.length > 0);
  if (shown.length === 0) return null;
  return (
    <Alert className='border-amber-500/60'>
      <AlertTitle>Disclaimer: read before using this data</AlertTitle>
      <AlertDescription>
        <div className='max-h-60 space-y-2 overflow-y-auto'>
          {shown.map((s) => (
            <div key={s.id}>
              {s.label && <p className='text-foreground font-medium'>{s.label}</p>}
              <ul className='list-disc pl-4'>
                {s.disclaimers.map((d) => (
                  <li key={`${d.kind}-${d.text}`}>
                    <span className='text-foreground font-medium'>{DISCLAIMER_LABEL[d.kind]}:</span>{' '}
                    {d.text}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </AlertDescription>
    </Alert>
  );
}
