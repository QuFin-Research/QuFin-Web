'use client';

import { useEffect } from 'react';
import { create } from 'zustand';

type Notice = { title: string; detail: string };

/** The warnings of the page on screen, listed by the header's Alerts button. */
export const usePageAlerts = create<{ notices: Notice[] }>(() => ({ notices: [] }));

/** A page-wide warning: it draws nothing here and is listed under Alerts while the page is up. */
export function PageAlert({ title, detail }: Notice) {
  useEffect(() => {
    const notice = { title, detail };
    usePageAlerts.setState((s) => ({ notices: [...s.notices, notice] }));
    return () =>
      usePageAlerts.setState((s) => ({ notices: s.notices.filter((n) => n !== notice) }));
  }, [title, detail]);
  return null;
}
