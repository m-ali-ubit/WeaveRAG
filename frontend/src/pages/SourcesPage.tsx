import { Check, Database, FileText, Link2, RefreshCw, ShieldCheck } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiClient, errorMessage, isAborted } from '../api/client';
import type { Grant, Schema } from '../api/types';
export default function SourcesPage({
  client,
  grants,
  refresh,
  setError,
}: {
  client: ApiClient;
  grants: Grant[];
  refresh: () => Promise<void>;
  setError: (message: string) => void;
}) {
  const [catalog, setCatalog] = useState<Schema<'SourceView'>[]>([]);
  const [documents, setDocuments] = useState<Schema<'DemoDocumentView'>[]>([]);
  const [working, setWorking] = useState(false);
  const [notice, setNotice] = useState('');
  const alive = useRef(true);
  const busy = useRef(false);
  const epoch = useRef(0);
  const pending = useRef<AbortController | null>(null);
  const api = client.request.bind(client);
  const load = useCallback(async () => {
    if (!alive.current) return;
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    const ticket = ++epoch.current;
    const [sources, docs] = await Promise.all([
      client.request<Schema<'SourceView'>[]>('/catalog/sources', 'GET', undefined, controller.signal),
      client.request<Schema<'DemoDocumentView'>[]>('/dev/documents', 'GET', undefined, controller.signal),
    ]);
    if (alive.current && ticket === epoch.current && !controller.signal.aborted) {
      setCatalog(sources);
      setDocuments(docs);
    }
  }, [client]);
  useEffect(() => {
    alive.current = true;
    void load().catch((reason) => {
      if (alive.current && !isAborted(reason)) setError(errorMessage(reason));
    });
    return () => {
      alive.current = false;
      ++epoch.current;
      pending.current?.abort();
    };
  }, [load, setError]);
  const action = async (fn: () => Promise<unknown>, message: string) => {
    if (busy.current) return;
    busy.current = true;
    setWorking(true);
    setNotice('');
    try {
      await fn();
      await Promise.all([refresh(), load()]);
      if (alive.current) setNotice(message);
    } catch (reason) {
      if (alive.current && !isAborted(reason)) setError(errorMessage(reason));
    } finally {
      busy.current = false;
      if (alive.current) setWorking(false);
    }
  };
  return (
    <div className="page-content">
      <span className="eyebrow">KNOWLEDGE THAT STAYS YOURS</span>
      <h1>Connected sources</h1>
      <p className="page-description">
        Choose where your answers come from. Your source permissions always apply.
      </p>
      <div className="info-strip">
        <ShieldCheck size={19} />
        <span>
          Only synthetic demo content is enabled. Real source connectors require verified delegated
          authorization.
        </span>
      </div>
      {notice && (
        <p className="success" role="status">
          <Check size={16} />
          {notice}
        </p>
      )}
      <h3 className="section-label">YOUR CONNECTIONS</h3>
      {grants.map((g) => (
        <div className="connection-card" key={g.id}>
          <span className="source-icon">
            <Database size={23} />
          </span>
          <div className="connection-details">
            <h3>
              {g.name}
              <span className={`pill ${g.active ? '' : 'muted'}`}>
                {g.active ? 'Connected' : 'Disconnected'}
              </span>
            </h3>
            <p>Synthetic documents · Development only</p>
          </div>
          <div className="connection-actions">
            {g.active ? (
              <>
                <label className="toggle-label">
                  <input
                    type="checkbox"
                    checked={g.selected}
                    disabled={working}
                    onChange={(e) =>
                      action(
                        () => api(`/source-grants/${g.id}/selection`, 'PUT', { selected: e.target.checked }),
                        'Source selection updated.',
                      )
                    }
                  />{' '}
                  Include in search
                </label>
                <button
                  className="button"
                  disabled={working || !g.selected}
                  onClick={() =>
                    action(async () => {
                      const job = await api<Schema<'SyncView'>>(`/source-grants/${g.id}/sync`, 'POST');
                      await api(`/dev/jobs/${job.job_id}/run`, 'POST');
                    }, 'Demo sync completed. Existing source permissions were preserved.')
                  }
                >
                  <RefreshCw size={14} /> Sync
                </button>
                <button
                  className="text-button danger"
                  disabled={working}
                  onClick={() =>
                    action(
                      () => api(`/source-grants/${g.id}/disconnect`, 'POST'),
                      'Source disconnected. Dependent answers are unavailable.',
                    )
                  }
                >
                  Disconnect
                </button>
              </>
            ) : (
              <button
                className="button"
                disabled={working}
                onClick={() =>
                  action(
                    () => api('/source-grants/demo/authorize', 'POST'),
                    'Source reconnected. Old grant dependencies remain unavailable.',
                  )
                }
              >
                <Link2 size={14} /> Reconnect
              </button>
            )}
          </div>
        </div>
      ))}
      <h3 className="section-label spaced">SOURCE CONNECTOR ROADMAP</h3>
      <div className="connector-grid">
        {catalog
          .filter((s) => s.id !== 'demo')
          .map((s, i) => (
            <div className="connector-card" key={s.id}>
              <span className={`provider-icon provider-${i}`}>
                {s.id === 'google_drive' ? '△' : 'S'}
              </span>
              <h3>{s.name}</h3>
              <p>{s.reason}</p>
              <span className="pill muted">
                {s.status === 'client_workspace_required' ? 'Client workspace required' : s.status}
              </span>
            </div>
          ))}
      </div>
      <div className="dev-section">
        <div>
          <h3>Try the permission boundary</h3>
          <p>
            Change your own synthetic read permission, then reopen a previous conversation to see the effect.
          </p>
        </div>
        <span className="tiny-tag">DEVELOPMENT TOOL</span>
      </div>
      <div className="permission-list">
        {documents.map((d) => (
          <div key={d.id}>
            <FileText size={17} />
            <span>{d.title}</span>
            <select
              aria-label={`Access for ${d.title}`}
              value={d.decision}
              disabled={working}
              onChange={(e) =>
                action(
                  () => api(`/dev/documents/${d.id}/access`, 'PUT', { decision: e.target.value }),
                  'Synthetic permission updated. Reopen your conversation to recheck access.',
                )
              }
            >
              <option value="allow">Allow</option>
              <option value="deny">Deny</option>
              <option value="unknown">Unknown / outage</option>
            </select>
          </div>
        ))}
      </div>
    </div>
  );
}
