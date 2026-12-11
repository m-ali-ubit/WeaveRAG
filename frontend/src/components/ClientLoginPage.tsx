import { useEffect, useState } from 'react';
import { ApiClient, errorMessage, isAborted } from '../api/client';
import type { Schema } from '../api/types';
import { Wordmark } from './Wordmark';

export function ClientLoginPage({ client, children }: { client: ApiClient; children: React.ReactNode }) {
  const query = new URLSearchParams(window.location.search);
  const [workspaceId, setWorkspaceId] = useState(query.get('workspace') || '');
  const [options, setOptions] = useState<Schema<'AuthOptions'> | null>(null);
  const [error, setError] = useState(query.has('signin_error') ? 'Sign-in could not be completed. Check your account and try again.' : '');
  const [pending, setPending] = useState(false);
  const invite = query.get('invite');
  useEffect(() => {
    const controller = new AbortController();
    client.request<Schema<'AuthOptions'>>(`/auth/options?workspace=${encodeURIComponent(workspaceId)}`, 'GET', undefined, controller.signal)
      .then(value => { if (!controller.signal.aborted) setOptions(value); })
      .catch(reason => { if (!isAborted(reason)) setError(errorMessage(reason)); });
    return () => controller.abort();
  }, [client, workspaceId]);
  if (options?.mock_mode && !workspaceId) return <>{children}</>;
  const signIn = async () => {
    if (pending) return;
    setPending(true); setError('');
    try {
      const params = new URLSearchParams({ workspace: workspaceId });
      if (invite) params.set('invite', invite);
      const start = await client.request<Schema<'OAuthStart'>>(`/oauth/start?${params}`);
      window.location.assign(start.url);
    } catch (reason) { setError(errorMessage(reason)); setPending(false); }
  };
  return <div className="login-page">
    <div className="login-brand"><Wordmark /><div><span className="eyebrow">YOUR KNOWLEDGE, CONNECTED</span><h1>Your workspace.<br />Your source permissions.</h1><p>Ask questions and follow the evidence in documents you can access.</p></div></div>
    <main className="login-panel"><h2>{options?.workspace?.name || 'Open your workspace'}</h2>
      {invite && <p>Accept your invitation by signing in with the invited account.</p>}
      <label className="settings-label">Workspace ID<input value={workspaceId} onChange={e => {setOptions(null); setWorkspaceId(e.target.value.trim());}} disabled={pending} autoComplete="off" /></label>
      {options?.workspace && <><p>Use your {options.workspace.source === 'google_drive' ? 'Google' : 'Microsoft'} organization account. Document permissions continue to apply.</p>
        <button className="button primary" disabled={pending} onClick={signIn}>{pending ? 'Opening sign-in…' : `Continue with ${options.workspace.source === 'google_drive' ? 'Google' : 'Microsoft'}`}</button></>}
      {!options && !error && <p role="status">Loading workspace…</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </main>
  </div>;
}
