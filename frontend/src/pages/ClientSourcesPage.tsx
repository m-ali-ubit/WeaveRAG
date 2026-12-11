import { useCallback, useEffect, useState } from 'react';
import { ApiClient, errorMessage, isAborted } from '../api/client';
import type { Schema, Session } from '../api/types';

export default function ClientSourcesPage({ client, session, refresh }: { client: ApiClient; session: Session; refresh: () => Promise<void> }) {
  const [source, setSource] = useState<Schema<'ConnectionView'> | null>(null);
  const [roots, setRoots] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [pending, setPending] = useState(false);
  const [nextSource, setNextSource] = useState('google_drive');
  const [organization, setOrganization] = useState('');
  const [adminEmail, setAdminEmail] = useState('');
  const [directoryId, setDirectoryId] = useState('');
  const admin = session.user.role === 'admin';
  const load = useCallback(async (signal?: AbortSignal) => {
    const value = await client.request<Schema<'ConnectionView'>>('/workspace/source', 'GET', undefined, signal);
    if (!signal?.aborted) {setSource(value); setRoots(value.roots.join('\n'));}
  }, [client]);
  useEffect(() => {const abort = new AbortController(); void load(abort.signal).catch(e => {if (!isAborted(e)) setError(errorMessage(e));}); return () => abort.abort();}, [load]);
  const action = async (fn: () => Promise<void>) => {if (pending) return; setPending(true); setError(''); setNotice(''); try {await fn(); await Promise.all([load(), refresh()]);} catch(e) {setError(errorMessage(e));} finally {setPending(false);}};
  const authorize = async () => {await action(async () => {const value = await client.request<Schema<'OAuthStart'>>('/workspace/source/authorize', 'POST'); window.location.assign(value.url);});};
  const reconnect = async () => {await action(async () => {const value = await client.request<Schema<'OAuthStart'>>(`/oauth/start?workspace=${encodeURIComponent(session.workspace.id)}`); window.location.assign(value.url);});};
  return <div className="page-content"><span className="eyebrow">KNOWLEDGE THAT STAYS YOURS</span><h1>Connected source</h1><p className="page-description">One document connection for your workspace. Each person's source permissions apply.</p>
    {error && <p className="error" role="alert">{error}</p>}{notice && <p className="success" role="status">{notice}</p>}
    <div className="connection-card"><div className="connection-details"><h3>{session.workspace.source === 'google_drive' ? 'Google Drive' : 'SharePoint'}</h3><p>{source?.status || 'Loading…'} · {session.workspace.organization}</p></div><button className="button" disabled={pending} onClick={reconnect}>Reconnect my identity</button>{admin && <button className="button" disabled={pending} onClick={authorize}>{source?.status === 'connected' ? 'Reconnect admin connection' : 'Connect source'}</button>}</div>
    {admin && <><form className="settings-form" onSubmit={e => {e.preventDefault(); void action(async () => {await client.request('/workspace/source', 'PUT', {roots: roots.split(/\s+/).filter(Boolean)}); setNotice('Source roots saved. Sync to index documents.');});}}><label className="settings-label">Document root folders<textarea required rows={4} value={roots} onChange={e => setRoots(e.target.value)} /><small>{session.workspace.source === 'google_drive' ? 'One Google Drive folder ID per line.' : 'One drive-id:item-id per line.'}</small></label><button className="button" disabled={pending || source?.status !== 'connected'}>Save roots</button></form>
      <div className="connection-actions"><button className="button primary" disabled={pending || !source?.roots.length} onClick={() => action(async () => {const result = await client.request<Schema<'SyncResult'>>('/workspace/source/sync', 'POST'); setNotice(`Indexed ${result.indexed} documents; skipped ${result.skipped}. ${result.warnings.join(' ')}`);})}>{pending ? 'Working…' : 'Sync documents'}</button><button className="button" disabled={pending || source?.status !== 'connected'} onClick={() => action(async () => {await client.request('/workspace/source/disconnect', 'POST'); setNotice('Source disconnected. Its answers are unavailable.');})}>Disconnect source</button></div>
      <details className="source-switch"><summary>Change document source</summary><p>Changing source signs everyone out and makes previous-source answers unavailable. Members need new invitations.</p><form className="settings-form" onSubmit={e => {e.preventDefault(); if (pending) return; setPending(true); void client.request<Schema<'InvitationLink'>>('/workspace/source/switch', 'POST', {source: nextSource, organization, admin_email: adminEmail, directory_subject: directoryId || null}).then(value => window.location.assign(value.link)).catch(e => {setError(errorMessage(e)); setPending(false);});}}>
        <label className="settings-label">New document source<select value={nextSource} onChange={e => setNextSource(e.target.value)}><option value="google_drive">Google Drive</option><option value="sharepoint">SharePoint</option></select></label>
        <label className="settings-label">{nextSource === 'google_drive' ? 'Google Workspace domain' : 'Microsoft tenant ID'}<input required value={organization} onChange={e => setOrganization(e.target.value)} /></label>
        <label className="settings-label">New administrator email<input type="email" required value={adminEmail} onChange={e => setAdminEmail(e.target.value)} /></label>
        {nextSource === 'sharepoint' && <label className="settings-label">Administrator directory object ID<input required value={directoryId} onChange={e => setDirectoryId(e.target.value)} /></label>}
        <button className="button" disabled={pending}>Change source and sign in</button>
      </form></details></>}
  </div>;
}
