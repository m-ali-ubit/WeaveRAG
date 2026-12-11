import { validResponse } from './validation';

export type HttpMethod = 'GET' | 'POST' | 'PUT' | 'DELETE';

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : 'The request could not be completed. Please retry.';
}
export function isAborted(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError';
}

export class ApiClient {
  private csrf = '';
  private lifetime = new AbortController();
  dispose(): void {
    this.csrf = '';
    this.lifetime.abort();
  }
  setCsrf(value: string): void {
    this.csrf = value;
  }

  async request<T>(
    path: string,
    method: HttpMethod = 'GET',
    body?: unknown,
    signal?: AbortSignal,
  ): Promise<T> {
    if (this.lifetime.signal.aborted) throw new DOMException('Session ended', 'AbortError');
    const requestSignal = signal ? AbortSignal.any([signal, this.lifetime.signal]) : this.lifetime.signal;
    let response: Response;
    try {
      response = await fetch(`/api/v1${path}`, {
        method,
        signal: requestSignal,
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          ...(method !== 'GET' ? { 'X-CSRF-Token': this.csrf } : {}),
        },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch (error) {
      if (isAborted(error)) throw error;
      throw new ApiError(0, 'The request could not be completed. Check your connection and retry.');
    }
    let result: unknown;
    try {
      result = await response.json();
    } catch (error) {
      if (isAborted(error)) throw error;
      throw new ApiError(response.status, 'The request could not be completed. Please retry.');
    }
    if (!response.ok) {
      const envelope = result as { error?: { message?: unknown } } | null;
      const message = envelope?.error?.message;
      throw new ApiError(
        response.status,
        typeof message === 'string' ? message : 'The request could not be completed. Please retry.',
      );
    }
    if (!validResponse(path, method, result))
      throw new ApiError(response.status, 'The response could not be read. Please retry.');
    return result as T;
  }
}
