import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiClient, errorMessage, isAborted } from '../api/client';
import type { Schema } from '../api/types';

export function useCitation(
  client: ApiClient,
  conversationId: string | null,
  reportError: (message: string) => void,
) {
  const [citation, setCitation] = useState<Schema<'CitationView'> | null>(null);
  const [loading, setLoading] = useState(false);
  const epoch = useRef(0);
  const read = useRef<AbortController | null>(null);
  const trigger = useRef<HTMLElement | null>(null);
  const close = useCallback(() => {
    ++epoch.current;
    read.current?.abort();
    setCitation(null);
    setLoading(false);
    trigger.current?.focus();
  }, []);
  useEffect(() => {
    close();
    return () => {
      ++epoch.current;
      read.current?.abort();
    };
  }, [conversationId, close]);
  const open = useCallback(
    async (id: string) => {
      read.current?.abort();
      setCitation(null);
      setLoading(true);
      trigger.current = document.activeElement as HTMLElement;
      const controller = new AbortController();
      read.current = controller;
      const ticket = ++epoch.current;
      try {
        const value = await client.request<Schema<'CitationView'>>(
          `/citations/${id}`,
          'GET',
          undefined,
          controller.signal,
        );
        if (ticket === epoch.current && !controller.signal.aborted) setCitation(value);
      } catch (reason) {
        if (ticket === epoch.current && !isAborted(reason)) reportError(errorMessage(reason));
      } finally {
        if (ticket === epoch.current) setLoading(false);
      }
    },
    [client, reportError],
  );
  return { citation, loading, open, close };
}
