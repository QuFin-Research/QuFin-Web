'use client';

import { useTimezoneMode } from '@/hooks/use-timezone-mode';
import { cn } from '@/lib/utils';

const BUTTON = 'rounded px-2.5 py-1 text-[11px] font-medium uppercase transition-colors';

/** Signed in: one UTC switch, local time being the default. Guests: LOCAL | UTC. */
export function TimezoneToggle() {
  const { tzMode, isSignedIn, showUtcWhenSignedIn, toggleUtcForSignedIn, setGuestTzMode } =
    useTimezoneMode();

  if (isSignedIn) {
    return (
      <button
        type='button'
        onClick={toggleUtcForSignedIn}
        aria-pressed={showUtcWhenSignedIn}
        aria-label={
          showUtcWhenSignedIn
            ? 'Showing UTC times. Click to return to your local time.'
            : 'Show times in UTC'
        }
        className={cn(
          BUTTON,
          'border',
          showUtcWhenSignedIn
            ? 'border-primary bg-primary text-primary-foreground'
            : 'border-border bg-muted text-muted-foreground hover:text-foreground'
        )}
      >
        UTC
      </button>
    );
  }
  return (
    <div className='bg-muted inline-flex items-center gap-0.5 rounded-md p-0.5'>
      {(['local', 'utc'] as const).map((mode) => (
        <button
          key={mode}
          type='button'
          aria-pressed={tzMode === mode}
          onClick={() => setGuestTzMode(mode)}
          className={cn(
            BUTTON,
            tzMode === mode
              ? 'bg-background text-foreground shadow-xs'
              : 'text-muted-foreground hover:text-foreground'
          )}
        >
          {mode}
        </button>
      ))}
    </div>
  );
}
