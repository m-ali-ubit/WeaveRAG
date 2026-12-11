import type { Schema } from './types';

export function record(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === 'object' && !Array.isArray(value);
}
function fields(
  value: unknown,
  strings: string[],
  numbers: string[] = [],
  booleans: string[] = [],
): value is Record<string, unknown> {
  return (
    record(value) &&
    strings.every((k) => typeof value[k] === 'string') &&
    numbers.every((k) => typeof value[k] === 'number' && Number.isFinite(value[k])) &&
    booleans.every((k) => typeof value[k] === 'boolean')
  );
}
const citation = (value: unknown) =>
  fields(value, ['id', 'evidence_id', 'title', 'locator', 'source_url', 'excerpt']);
export function isAnswer(value: unknown): value is Schema<'AnswerView'> {
  return (
    fields(value, ['message_id', 'answer_markdown', 'status', 'coverage']) &&
    ['answered', 'partial', 'insufficient_evidence'].includes(String(value.status)) &&
    ['sufficient', 'partial', 'none'].includes(String(value.coverage)) &&
    Array.isArray(value.warnings) &&
    value.warnings.every((w) => typeof w === 'string') &&
    Array.isArray(value.citations) &&
    value.citations.every(citation)
  );
}
const conversation = (v: unknown) => fields(v, ['id', 'title'], ['created_at']);
const grant = (v: unknown) =>
  fields(v, ['id', 'connection_id', 'name', 'connector'], ['generation'], ['active', 'selected']);
const list = (v: unknown, check: (item: unknown) => boolean) => Array.isArray(v) && v.every(check);

// Validate data before it can enter React state; generated types only protect compile-time callers.
export function validResponse(path: string, method: string, value: unknown): boolean {
  if (path === '/session' || path === '/dev/login')
    return fields(value, ['csrf_token', 'mode']) && fields(value.user, ['id', 'name', 'role']) && fields(value.workspace, ['id', 'name', 'source', 'organization'], ['generation']);
  const workspace = (v: unknown) => fields(v, ['id', 'name', 'source', 'organization'], ['generation']);
  const provider = (v: unknown) => fields(v, ['id', 'provider', 'name', 'model', 'status'], ['version'], ['active']);
  const invitation = (v: unknown) => fields(v, ['id', 'email', 'role'], ['expires_at'], ['consumed']);
  if (path.startsWith('/auth/options?')) return fields(value, [], [], ['mock_mode']) && (value.workspace == null || workspace(value.workspace));
  if (path.startsWith('/oauth/start?') || path === '/workspace/source/authorize') return fields(value, ['url']);
  if (path === '/workspace') return workspace(value);
  if (path === '/workspace/members') return list(value, v => fields(v, ['id', 'name', 'email', 'role'], [], ['active']));
  if (path === '/workspace/invitations') return method === 'GET' ? list(value, invitation) : invitation(value) && fields(value, ['link']);
  if (path === '/workspace/source/switch') return invitation(value) && fields(value, ['link']);
  if (path === '/workspace/source') return fields(value, ['source', 'name', 'status'], ['generation'], ['identity_connected']) && (value.id == null || typeof value.id === 'string') && list(value.roots, v => typeof v === 'string');
  if (path === '/workspace/source/sync') return fields(value, [], ['indexed', 'skipped']) && list(value.warnings, v => typeof v === 'string');
  if (path === '/workspace/providers/options') return record(value) && Object.values(value).every(v => list(v, m => typeof m === 'string'));
  if (path === '/workspace/providers') return method === 'GET' ? list(value, provider) : provider(value);
  if (path.startsWith('/workspace/providers/') && method !== 'DELETE') return provider(value);
  if (path === '/conversations') return method === 'GET' ? list(value, conversation) : conversation(value);
  if (method === 'GET' && /^\/conversations\/[^/]+$/.test(path))
    return (
      fields(value, ['id', 'title']) &&
      list(
        value.turns,
        (v) =>
          fields(v, ['request_id', 'question', 'state'], [], ['unavailable']) &&
          (v.answer == null || isAnswer(v.answer)),
      )
    );
  if (path.endsWith('/requests'))
    return (
      fields(value, ['request_id', 'events_path', 'state']) &&
      value.events_path === `/api/v1/chat-requests/${encodeURIComponent(String(value.request_id))}/events`
    );
  if (path === '/source-grants') return list(value, grant);
  if (path.startsWith('/citations/')) return citation(value);
  if (path === '/catalog/models') return list(value, v => fields(v, ['id', 'name', 'provider'], [], ['development_only']));
  if (path === '/catalog/sources')
    return list(value, (v) => fields(v, ['id', 'name', 'status', 'reason'], [], ['eligible']));
  if (path === '/dev/documents') return list(value, (v) => fields(v, ['id', 'title', 'decision']));
  if (path === '/admin/providers') return list(value, (v) => fields(v, ['id', 'name', 'status', 'reason']));
  if (path === '/admin/audit')
    return list(value, (v) => fields(v, ['id', 'action', 'object_id', 'result'], ['created_at']));
  if (path === '/admin/jobs')
    return list(
      value,
      (v) =>
        fields(v, ['id', 'state'], ['created_at']) &&
        (v.safe_error === null || typeof v.safe_error === 'string'),
    );
  if (path.endsWith('/sync')) return fields(value, ['job_id', 'state']);
  // Other mutation responses aren't rendered or dereferenced by the client.
  return record(value);
}
