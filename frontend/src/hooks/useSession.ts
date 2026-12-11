import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiClient, ApiError, errorMessage, isAborted } from '../api/client';
import type { Persona, Session } from '../api/types';

export function useSession() {
  const [bootstrapClient] = useState(() => new ApiClient());
  const [client, setClient] = useState(bootstrapClient);
  const [session, setSession] = useState<Session | null>(null);
  const [sessionKey, setSessionKey] = useState('');
  const [loading, setLoading] = useState(true);
  const [loginPending, setLoginPending] = useState(false);
  const [error, setError] = useState('');
  const epoch = useRef(0);
  const controller = useRef<AbortController | null>(null);
  const pending = useRef(false);
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    const ticket = ++epoch.current;
    const abort = new AbortController();
    controller.current = abort;
    bootstrapClient
      .request<Session>('/session', 'GET', undefined, abort.signal)
      .then((value) => {
        if (ticket !== epoch.current || !alive.current) return;
        bootstrapClient.setCsrf(value.csrf_token);
        setSession(value);
        setSessionKey(`${value.user.id}:${ticket}`);
      })
      .catch((reason) => {
        if (ticket !== epoch.current || !alive.current || isAborted(reason)) return;
        if (!(reason instanceof ApiError && reason.status === 401)) setError(errorMessage(reason));
      })
      .finally(() => {
        if (ticket === epoch.current && alive.current) setLoading(false);
      });
    return () => {
      alive.current = false;
      ++epoch.current;
      abort.abort();
      controller.current?.abort();
    };
  }, [bootstrapClient]);

  const signIn = useCallback(
    async (subject: Persona) => {
      if (pending.current) return;
      pending.current = true;
      setLoginPending(true);
      setError('');
      controller.current?.abort();
      const abort = new AbortController();
      controller.current = abort;
      const ticket = ++epoch.current;
      try {
        const nextClient = new ApiClient();
        const value = await nextClient.request<Session>('/dev/login', 'POST', { subject }, abort.signal);
        if (ticket !== epoch.current || !alive.current) return;
        client.dispose();
        nextClient.setCsrf(value.csrf_token);
        setClient(nextClient);
        setSession(value);
        setSessionKey(`${value.user.id}:${ticket}`);
      } catch (reason) {
        if (ticket === epoch.current && alive.current && !isAborted(reason)) setError(errorMessage(reason));
      } finally {
        pending.current = false;
        if (ticket === epoch.current && alive.current) {
          setLoginPending(false);
          setLoading(false);
        }
      }
    },
    [client],
  );

  const signOut = useCallback(async () => {
    await client.request('/logout', 'POST');
    ++epoch.current;
    controller.current?.abort();
    client.dispose();
    setClient(new ApiClient());
    setSession(null);
    setSessionKey('');
    setError('');
  }, [client]);
  return { client, session, sessionKey, loading, loginPending, error, signIn, signOut };
}
