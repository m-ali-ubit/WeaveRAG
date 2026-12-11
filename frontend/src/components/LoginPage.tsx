import { ArrowRight, ShieldCheck } from 'lucide-react';
import type { Persona } from '../api/types';
import { Wordmark } from './Wordmark';

export function LoginPage({
  error,
  pending,
  signIn,
}: {
  error: string;
  pending: boolean;
  signIn: (subject: Persona) => Promise<void>;
}) {
  return (
    <div className="login-page">
      <div className="login-brand">
        <Wordmark />
        <div>
          <span className="eyebrow">YOUR KNOWLEDGE, CONNECTED</span>
          <h1>
            A little less searching.
            <br />A lot more knowing.
          </h1>
          <p>Bring your workspace knowledge together. Find answers with evidence you can follow.</p>
        </div>
        <span className="login-foot">
          <ShieldCheck size={16} /> Built around your source permissions
        </span>
      </div>
      <main className="login-panel">
        <span className="badge">LOCAL DEVELOPMENT</span>
        <h2>Meet your workspace.</h2>
        <p>This is a synthetic demo. Choose a persona to explore chat and test access boundaries.</p>
        <button className="persona" disabled={pending} onClick={() => signIn('alice')}>
          <span className="avatar">AM</span>
          <span>
            <strong>Alice Morgan</strong>
            <small>Team, engineering & finance documents</small>
          </span>
          <ArrowRight size={18} />
        </button>
        <button className="persona" disabled={pending} onClick={() => signIn('bob')}>
          <span className="avatar blue">BC</span>
          <span>
            <strong>Bob Chen</strong>
            <small>Team handbook & purchasing policy</small>
          </span>
          <ArrowRight size={18} />
        </button>
        <button className="persona" disabled={pending} onClick={() => signIn('admin')}>
          <span className="avatar beige">AD</span>
          <span>
            <strong>Administrator</strong>
            <small>Configuration access · handbook only</small>
          </span>
          <ArrowRight size={18} />
        </button>
        {error && (
          <div role="alert" className="error">
            {error}
          </div>
        )}
        <p className="login-note">
          <ShieldCheck size={15} /> Demo login is disabled in production.
        </p>
      </main>
    </div>
  );
}
