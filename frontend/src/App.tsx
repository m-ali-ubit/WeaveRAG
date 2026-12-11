import { ClientLoginPage } from './components/ClientLoginPage';
import { LoginPage } from './components/LoginPage';
import { Wordmark } from './components/Wordmark';
import { WorkspaceShell } from './components/WorkspaceShell';
import { useSession } from './hooks/useSession';

export default function App() {
  const session = useSession();
  if (session.loading)
    return (
      <div className="loading">
        <Wordmark dark />
        <p>Opening your workspace…</p>
      </div>
    );
  if (!session.session)
    return <ClientLoginPage client={session.client}><LoginPage error={session.error} pending={session.loginPending} signIn={session.signIn} /></ClientLoginPage>;
  return (
    <WorkspaceShell
      key={session.sessionKey}
      session={session.session}
      sessionKey={session.sessionKey}
      client={session.client}
      signOut={session.signOut}
    />
  );
}
