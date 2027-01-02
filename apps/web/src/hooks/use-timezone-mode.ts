'use client';

import { useSyncExternalStore } from 'react';
import { useQuery } from '@tanstack/react-query';
import { create } from 'zustand';
import { authQueries } from '@/features/auth/api/queries';
import { authEnabled } from '@/features/auth/api/service';
import type { TzMode } from '@/features/calendar/lib/calendar-utils';

/** One choice for every page, kept while the app is open. */
const useChoice = create<{ guestTzMode: TzMode; showUtcWhenSignedIn: boolean }>(() => ({
  guestTzMode: 'utc',
  showUtcWhenSignedIn: false
}));

const setGuestTzMode = (guestTzMode: TzMode) => useChoice.setState({ guestTzMode });
const toggleUtcForSignedIn = () =>
  useChoice.setState((s) => ({ showUtcWhenSignedIn: !s.showUtcWhenSignedIn }));
const never = () => () => {};

/** Signed-in users see their own time unless they ask for UTC; guests choose, UTC first. */
export function useTimezoneMode() {
  const { data: user } = useQuery({ ...authQueries.me(), enabled: authEnabled });
  const { guestTzMode, showUtcWhenSignedIn } = useChoice();
  // The server does not know the reader's clock, so the first render is UTC on both sides.
  const mounted = useSyncExternalStore(
    never,
    () => true,
    () => false
  );
  const isSignedIn = Boolean(authEnabled && user);
  const tzMode: TzMode = !mounted
    ? 'utc'
    : isSignedIn
      ? showUtcWhenSignedIn
        ? 'utc'
        : 'local'
      : guestTzMode;
  return { tzMode, isSignedIn, showUtcWhenSignedIn, toggleUtcForSignedIn, setGuestTzMode };
}
