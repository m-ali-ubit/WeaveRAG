import { useCallback, useEffect, useState } from 'react';
import { ApiClient, errorMessage, isAborted } from '../api/client';
import type { Schema, Session } from '../api/types';

export default function MembersPage({ client, session }: { client: ApiClient; session: Session }) {
  const [members, setMembers] = useState<Schema<'MemberView'>[]>([]);
  const [invitations, setInvitations] = useState<Schema<'InvitationView'>[]>([]);
  const [email, setEmail] = useState('');
  const [role, setRole] = useState('user');
  const [directoryId, setDirectoryId] = useState('');
  const [link, setLink] = useState('');
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  const load = useCallback(async (signal?: AbortSignal) => {
    const [people, invites] = await Promise.all([
      client.request<Schema<'MemberView'>[]>('/workspace/members', 'GET', undefined, signal),
      client.request<Schema<'InvitationView'>[]>('/workspace/invitations', 'GET', undefined, signal),
    ]);
    if (!signal?.aborted) {setMembers(people); setInvitations(invites);}
  }, [client]);
  useEffect(() => {const abort = new AbortController(); void load(abort.signal).catch(e => {if (!isAborted(e)) setError(errorMessage(e));}); return () => abort.abort();}, [load]);
  const action = async (fn: () => Promise<unknown>) => {
    if (pending) return; setPending(true); setError('');
    try {await fn(); await load();} catch (e) {setError(errorMessage(e));} finally {setPending(false);}
  };
  return <div className="page-content"><span className="eyebrow">WORKSPACE ADMINISTRATION</span><h1>Members & invitations</h1><p className="page-description">Invite your team. Each member keeps their own document permissions.</p>
    {error && <p className="error" role="alert">{error}</p>}
    <form className="settings-form" onSubmit={e => {e.preventDefault(); void action(async () => {
      const result = await client.request<Schema<'InvitationLink'>>('/workspace/invitations', 'POST', {email, role, directory_subject: directoryId || null});
      setLink(result.link); setEmail(''); setDirectoryId('');
    });}}>
      <label className="settings-label">Email<input type="email" required value={email} onChange={e => setEmail(e.target.value)} /></label>
      <label className="settings-label">Role<select value={role} onChange={e => setRole(e.target.value)}><option value="user">Member</option><option value="admin">Administrator</option></select></label>
      {session.workspace.source === 'sharepoint' && <label className="settings-label">Microsoft directory object ID<input required value={directoryId} onChange={e => setDirectoryId(e.target.value)} /><small>Use the invited person's object ID from your Microsoft tenant.</small></label>}
      <button className="button primary" disabled={pending}>Create invitation</button>
    </form>
    {link && <div className="invitation-result" role="status"><label className="settings-label">Invitation link<input readOnly value={link} onFocus={e => e.target.select()} /></label><p>Share this one-time link with the invited person. It expires in seven days.</p></div>}
    <h2 className="section-label spaced">MEMBERS</h2>
    {members.map(member => <div className="connection-card" key={member.id}><div className="connection-details"><h3>{member.name}</h3><p>{member.email || 'Development account'} · {member.role} · {member.active ? 'Active' : 'Removed'}</p></div>
      {member.active && member.id !== session.user.id && <button className="button" disabled={pending} onClick={() => action(() => client.request(`/workspace/members/${member.id}`, 'DELETE'))}>Remove {member.name}</button>}</div>)}
    <h2 className="section-label spaced">INVITATIONS</h2>
    {invitations.filter(i => !i.consumed).map(i => <div className="connection-card" key={i.id}><div className="connection-details"><h3>{i.email}</h3><p>{i.role} · Expires {new Date(i.expires_at * 1000).toLocaleDateString()}</p></div><button className="button" disabled={pending} onClick={() => action(() => client.request(`/workspace/invitations/${i.id}`, 'DELETE'))}>Revoke invitation for {i.email}</button></div>)}
  </div>;
}
