import { useCallback, useEffect, useState } from 'react';
import { ApiClient, errorMessage, isAborted } from '../api/client';
import type { Schema } from '../api/types';

export default function ProviderSettingsPage({ client }: { client: ApiClient }) {
  const [providers, setProviders] = useState<Schema<'ProviderView'>[]>([]);
  const [options, setOptions] = useState<Record<string, string[]>>({});
  const [provider, setProvider] = useState('openai');
  const [name, setName] = useState('');
  const [model, setModel] = useState('');
  const [key, setKey] = useState('');
  const [rotation, setRotation] = useState('');
  const [rotationKey, setRotationKey] = useState('');
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  const load = useCallback(async (signal?: AbortSignal) => {
    const [configs, choices] = await Promise.all([client.request<Schema<'ProviderView'>[]>('/workspace/providers', 'GET', undefined, signal), client.request<Record<string, string[]>>('/workspace/providers/options', 'GET', undefined, signal)]);
    if (!signal?.aborted) {setProviders(configs); setOptions(choices);}
  }, [client]);
  useEffect(() => {const abort = new AbortController(); void load(abort.signal).catch(e => {if (!isAborted(e)) setError(errorMessage(e));}); return () => abort.abort();}, [load]);
  const action = async (fn: () => Promise<unknown>) => {if(pending) return; setPending(true); setError(''); try {await fn(); await load();} catch(e) {setError(errorMessage(e));} finally {setPending(false);}};
  const selectedModel = options[provider]?.includes(model) ? model : options[provider]?.[0] || '';
  return <div className="page-content"><span className="eyebrow">WORKSPACE INTELLIGENCE</span><h1>Models & providers</h1><p className="page-description">Save multiple provider configurations and activate one for chat. Keys are stored securely and are never shown again.</p>
    {error && <p role="alert" className="error">{error}</p>}
    <form className="settings-form" onSubmit={e => {e.preventDefault(); const value = key; setKey(''); void action(() => client.request('/workspace/providers', 'POST', {provider, name, model: selectedModel, api_key: value}));}}>
      <label className="settings-label">Provider<select value={provider} onChange={e => {setProvider(e.target.value); setModel('');}}><option value="openai">OpenAI</option><option value="anthropic">Anthropic Claude</option></select></label>
      <label className="settings-label">Configuration name<input required maxLength={100} value={name} onChange={e => setName(e.target.value)} /></label>
      <label className="settings-label">Model<select required value={selectedModel} onChange={e => setModel(e.target.value)}>{(options[provider] || []).map(m => <option key={m}>{m}</option>)}</select></label>
      <label className="settings-label">API key<input required minLength={8} type="password" autoComplete="off" value={key} onChange={e => setKey(e.target.value)} /></label>
      <button className="button primary" disabled={pending || !selectedModel}>Save provider</button>
    </form>
    <h2 className="section-label spaced">CONFIGURED PROVIDERS</h2>
    {!providers.length && <p>No providers configured yet. Add a provider and activate it to enable chat.</p>}
    {providers.map(p => <div className="connection-card" key={p.id}><div className="connection-details"><h3>{p.name} <span className="pill">{p.active ? 'Active' : 'Inactive'}</span></h3><p>{p.provider} · {p.model}</p></div><div className="connection-actions"><button className="button" disabled={pending || p.active} onClick={() => action(() => client.request(`/workspace/providers/${p.id}/activate`, 'POST'))}>Activate {p.name}</button><button className="button" disabled={pending} onClick={() => {setRotation(p.id); setRotationKey('');}}>Rotate key for {p.name}</button><button className="button" disabled={pending} onClick={() => action(() => client.request(`/workspace/providers/${p.id}`, 'DELETE'))}>Delete {p.name}</button></div></div>)}
    {rotation && <form className="settings-form" onSubmit={e => {e.preventDefault(); const value = rotationKey; setRotationKey(''); void action(async () => {await client.request(`/workspace/providers/${rotation}/credential`, 'PUT', {api_key: value}); setRotation('');});}}><label className="settings-label">Replacement API key<input type="password" autoComplete="off" required minLength={8} value={rotationKey} onChange={e => setRotationKey(e.target.value)} /></label><button className="button" disabled={pending}>Save replacement key</button><button type="button" className="text-button" onClick={() => {setRotation(''); setRotationKey('');}}>Cancel rotation</button></form>}
  </div>;
}
