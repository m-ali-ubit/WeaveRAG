import { CircleHelp, ShieldCheck, Sparkles } from 'lucide-react';
import { useEffect, useState } from 'react';
import { ApiClient, errorMessage, isAborted } from '../api/client';
import type { Schema } from '../api/types';
export default function ProvidersPage({ client }: { client: ApiClient }) {
  const [providers, setProviders] = useState<Schema<'ProviderStatus'>[]>([]);
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    client
      .request<Schema<'ProviderStatus'>[]>('/admin/providers', 'GET', undefined, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) setProviders(value);
      })
      .catch((reason) => {
        if (!controller.signal.aborted && !isAborted(reason)) setError(errorMessage(reason));
      });
    return () => controller.abort();
  }, [client]);
  return (
    <div className="page-content">
      <span className="eyebrow">A FLEXIBLE INTELLIGENCE LAYER</span>
      <h1>Models & providers</h1>
      <p className="page-description">
        Generation and embedding profiles are separate. Switching generation will not rebuild your corpus.
      </p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="info-strip">
        <CircleHelp size={19} />
        <span>
          This release uses a local extractive demo. External generation, API credentials, and embeddings are
          not enabled.
        </span>
      </div>
      <div className="connection-card">
        <span className="source-icon">
          <Sparkles size={22} />
        </span>
        <div className="connection-details">
          <h3>
            Evidence excerpts <span className="pill">Active demo</span>
          </h3>
          <p>Local sentence selection · No external API requests · No API key required</p>
        </div>
      </div>
      <h3 className="section-label spaced">PLANNED GENERATION ADAPTERS</h3>
      <div className="connector-grid">
        {providers.map((p) => (
          <div className="connector-card" key={p.id}>
            <span className="provider-icon">
              <Sparkles size={23} />
            </span>
            <h3>{p.name}</h3>
            <p>{p.reason}</p>
            <span className="pill muted">Not configured</span>
          </div>
        ))}
      </div>
      <div className="dev-section">
        <div>
          <h3>Before connecting a real provider</h3>
          <p>
            Approve processors, select account-supported model profiles, and validate encrypted credentials
            server-side.
          </p>
        </div>
        <ShieldCheck size={24} />
      </div>
    </div>
  );
}
