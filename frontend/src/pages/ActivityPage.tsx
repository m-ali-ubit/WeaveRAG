import { RefreshCw } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiClient, errorMessage, isAborted } from '../api/client';
import type { Schema } from '../api/types';
export default function ActivityPage({ client }: { client: ApiClient }) {
  const [audit, setAudit] = useState<Schema<'AuditView'>[]>([]);
  const [jobs, setJobs] = useState<Schema<'JobView'>[]>([]);
  const [error, setError] = useState('');
  const epoch = useRef(0);
  const pending = useRef<AbortController | null>(null);
  const load = useCallback(async () => {
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    const ticket = ++epoch.current;
    setError('');
    try {
      const [a, j] = await Promise.all([
        client.request<Schema<'AuditView'>[]>('/admin/audit', 'GET', undefined, controller.signal),
        client.request<Schema<'JobView'>[]>('/admin/jobs', 'GET', undefined, controller.signal),
      ]);
      if (ticket === epoch.current && !controller.signal.aborted) {
        setAudit(a);
        setJobs(j);
      }
    } catch (reason) {
      if (ticket === epoch.current && !isAborted(reason)) setError(errorMessage(reason));
    }
  }, [client]);
  useEffect(() => {
    void load();
    return () => {
      ++epoch.current;
      pending.current?.abort();
    };
  }, [load]);
  return (
    <div className="page-content">
      <span className="eyebrow">A HEALTHY WORKSPACE</span>
      <div className="page-title-row">
        <h1>Activity</h1>
        <button className="button" onClick={load}>
          <RefreshCw size={14} /> Refresh
        </button>
      </div>
      <p className="page-description">
        Content-free operational records. Administration grants no additional document access.
      </p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <h3 className="section-label">SYNC JOBS</h3>
      <div className="activity-table">
        <div className="table-head">
          <span>Job</span>
          <span>Time</span>
          <span>Status</span>
        </div>
        {jobs.length ? (
          jobs.map((j) => (
            <div key={j.id}>
              <span className="mono">{j.id.slice(0, 8)}</span>
              <span>{new Date(j.created_at * 1000).toLocaleString()}</span>
              <span className="pill muted">{j.state}</span>
            </div>
          ))
        ) : (
          <p>No sync jobs yet. Run a demo sync from Connected sources.</p>
        )}
      </div>
      <h3 className="section-label spaced">AUDIT TRAIL</h3>
      <div className="activity-table">
        <div className="table-head">
          <span>Action</span>
          <span>Time</span>
          <span>Result</span>
        </div>
        {audit.map((a) => (
          <div key={a.id}>
            <span>{a.action}</span>
            <span>{new Date(a.created_at * 1000).toLocaleString()}</span>
            <span className="pill">{a.result}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
