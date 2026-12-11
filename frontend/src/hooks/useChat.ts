import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiClient, errorMessage, isAborted } from '../api/client';
import { subscribeAnswer } from '../api/events';
import type { Conversation, Schema, Turn } from '../api/types';

export function useChat(
  client: ApiClient,
  refresh: () => Promise<void>,
  reportError: (message: string) => void,
) {
  const [active, setActive] = useState<string | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState('');
  const [requestId, setRequestId] = useState('');
  const activeId = useRef<string | null>(null);
  const busyRef = useRef(false);
  const closeStream = useRef<(() => void) | null>(null);
  const epoch = useRef(0);
  const historyEpoch = useRef(0);
  const historyRead = useRef<AbortController | null>(null);
  const submission = useRef<AbortController | null>(null);
  const currentRequest = useRef('');
  const cancelPending = useRef(false);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      ++epoch.current;
      ++historyEpoch.current;
      closeStream.current?.();
      historyRead.current?.abort();
      submission.current?.abort();
    };
  }, []);
  const setConversation = useCallback((id: string | null) => {
    activeId.current = id;
    setActive(id);
  }, []);
  const newConversation = useCallback(() => {
    if (busyRef.current) return;
    ++historyEpoch.current;
    historyRead.current?.abort();
    setConversation(null);
    setTurns([]);
    reportError('');
  }, [reportError, setConversation]);
  const openConversation = useCallback(
    async (id: string) => {
      if (busyRef.current) return;
      reportError('');
      historyRead.current?.abort();
      const controller = new AbortController();
      historyRead.current = controller;
      const ticket = ++historyEpoch.current;
      setConversation(id);
      setTurns([]);
      try {
        const history = await client.request<Schema<'HistoryView'>>(
          `/conversations/${id}`,
          'GET',
          undefined,
          controller.signal,
        );
        if (alive.current && ticket === historyEpoch.current && !controller.signal.aborted)
          setTurns(history.turns);
      } catch (reason) {
        if (alive.current && ticket === historyEpoch.current && !isAborted(reason))
          reportError(errorMessage(reason));
      }
    },
    [client, reportError, setConversation],
  );
  const submit = useCallback(
    async (text: string, sourceIds: string[]): Promise<boolean> => {
      if (!text.trim() || busyRef.current) return false;
      busyRef.current = true;
      setBusy(true);
      reportError('');
      setStage('Preparing your question');
      ++historyEpoch.current;
      historyRead.current?.abort();
      const ticket = ++epoch.current;
      const controller = new AbortController();
      submission.current = controller;
      const current = () => alive.current && ticket === epoch.current;
      const finish = () => {
        busyRef.current = false;
        setBusy(false);
        setRequestId('');
        currentRequest.current = '';
        closeStream.current = null;
      };
      try {
        let id = activeId.current;
        if (!id) {
          const conversation = await client.request<Conversation>(
            '/conversations',
            'POST',
            { title: 'New conversation' },
            controller.signal,
          );
          if (!current()) return false;
          id = conversation.id;
          setConversation(id);
          void refresh(); // Independent sidebar read must not delay request creation.
        }
        const body: Schema<'ChatInput'> = {
          question: text.trim(),
          model_profile_id: 'active',
          source_connection_ids: sourceIds,
          client_request_id: crypto.randomUUID(),
        };
        const request = await client.request<Schema<'RequestView'>>(
          `/conversations/${id}/requests`,
          'POST',
          body,
          controller.signal,
        );
        if (!current()) return false;
        setRequestId(request.request_id);
        currentRequest.current = request.request_id;
        setTurns((old) => [
          ...old,
          {
            request_id: request.request_id,
            question: text,
            state: 'running',
            answer: null,
            unavailable: false,
          },
        ]);
        const update = (state: string, answer: Schema<'AnswerView'> | null = null) => {
          setTurns((old) =>
            old.map((turn) => (turn.request_id === request.request_id ? { ...turn, state, answer } : turn)),
          );
        };
        closeStream.current = subscribeAnswer(request.events_path, {
          stage: (value) => {
            if (current()) setStage(value);
          },
          completed: (answer) => {
            if (current()) {
              update('completed', answer);
              finish();
            }
          },
          failed: (message) => {
            if (current()) {
              reportError(message);
              update('failed');
              finish();
            }
          },
          cancelled: () => {
            if (current()) {
              update('cancelled');
              finish();
            }
          },
        });
        return true;
      } catch (reason) {
        if (current()) {
          if (!isAborted(reason)) reportError(errorMessage(reason));
          finish();
        }
        return false;
      }
    },
    [client, refresh, reportError, setConversation],
  );
  const cancel = useCallback(async () => {
    const id = currentRequest.current;
    const ticket = epoch.current;
    if (!id || cancelPending.current) return;
    cancelPending.current = true;
    try {
      await client.request(`/chat-requests/${id}/cancel`, 'POST');
      if (!alive.current || epoch.current !== ticket || currentRequest.current !== id) return;
      ++epoch.current;
      closeStream.current?.();
      closeStream.current = null;
      busyRef.current = false;
      setBusy(false);
      setRequestId('');
      currentRequest.current = '';
      setTurns((old) =>
        old.map((turn) => (turn.request_id === id ? { ...turn, state: 'cancelled', answer: null } : turn)),
      );
    } catch (reason) {
      if (alive.current && epoch.current === ticket && currentRequest.current === id && !isAborted(reason))
        reportError(errorMessage(reason));
    } finally {
      cancelPending.current = false;
    }
  }, [client, reportError]);
  const deleteActive = useCallback(async () => {
    const id = activeId.current;
    if (!id || busyRef.current) return;
    try {
      await client.request(`/conversations/${id}`, 'DELETE');
      if (alive.current && activeId.current === id) {
        newConversation();
        void refresh();
      }
    } catch (reason) {
      if (alive.current) reportError(errorMessage(reason));
    }
  }, [client, newConversation, refresh, reportError]);
  return {
    active,
    turns,
    busy,
    stage,
    requestId,
    setStage,
    openConversation,
    newConversation,
    submit,
    cancel,
    deleteActive,
  };
}
