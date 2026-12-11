import { isAnswer, record } from './validation';
import type { Schema } from './types';

export interface AnswerEventHandlers {
  stage(value: string): void;
  completed(answer: Schema<'AnswerView'>): void;
  failed(message: string): void;
  cancelled(): void;
}
const malformed = 'The answer could not be read. Please retry.';

export function subscribeAnswer(path: string, handlers: AnswerEventHandlers): () => void {
  const source = new EventSource(path);
  let closed = false;
  const close = () => {
    if (!closed) {
      closed = true;
      source.close();
    }
  };
  const fail = (message: string) => {
    if (!closed) {
      close();
      handlers.failed(message);
    }
  };
  function listen(name: string, callback: (value: unknown) => void) {
    source.addEventListener(name, (event) => {
      if (closed) return;
      try {
        callback(JSON.parse((event as MessageEvent).data));
      } catch {
        fail(malformed);
      }
    });
  }
  listen('stage', (value) => {
    if (!record(value) || typeof value.stage !== 'string') {
      fail(malformed);
      return;
    }
    handlers.stage(value.stage);
  });
  listen('completed', (value) => {
    if (!isAnswer(value)) {
      fail(malformed);
      return;
    }
    close();
    handlers.completed(value);
  });
  listen('failed', (value) => {
    if (!record(value) || typeof value.code !== 'string') {
      fail(malformed);
      return;
    }
    fail(
      value.code === 'SOURCE_ACCESS_UNAVAILABLE'
        ? 'Source access could not be verified. Try reconnecting your source.'
        : 'The answer could not be completed. Please retry.',
    );
  });
  listen('cancelled', (value) => {
    if (!record(value) || typeof value.request_id !== 'string') {
      fail(malformed);
      return;
    }
    close();
    handlers.cancelled();
  });
  source.onerror = () => fail('Connection interrupted. Reopen this conversation to check its status.');
  return close;
}
