import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiClient, errorMessage, isAborted } from '../api/client';
import type { Conversation, Grant, Schema } from '../api/types';

export function useWorkspace(client: ApiClient, sessionKey: string, reportError: (message: string) => void) {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [grants, setGrants] = useState<Grant[]>([]);
  const [models, setModels] = useState<Schema<'ModelView'>[]>([]);
  const epoch = useRef(0);
  const pending = useRef<AbortController | null>(null);
  const refresh = useCallback(async () => {
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    const ticket = ++epoch.current;
    try {
      const [history, sources, profiles] = await Promise.all([
        client.request<Conversation[]>('/conversations', 'GET', undefined, controller.signal),
        client.request<Grant[]>('/source-grants', 'GET', undefined, controller.signal),
        client.request<Schema<'ModelView'>[]>('/catalog/models', 'GET', undefined, controller.signal),
      ]);
      if (ticket === epoch.current && !controller.signal.aborted) {
        setConversations(history);
        setGrants(sources);
        setModels(profiles);
      }
    } catch (reason) {
      if (ticket === epoch.current && !isAborted(reason)) reportError(errorMessage(reason));
    }
  }, [client, sessionKey, reportError]);
  useEffect(() => {
    void refresh();
    return () => {
      ++epoch.current;
      pending.current?.abort();
    };
  }, [refresh]);
  return { conversations, grants, models, refresh };
}
