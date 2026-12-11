import { Activity, lazy, Suspense, useCallback, useRef, useState } from 'react';
import { ApiClient, errorMessage } from '../api/client';
import type { Page, Session } from '../api/types';
import { useChat } from '../hooks/useChat';
import { useCitation } from '../hooks/useCitation';
import { useWorkspace } from '../hooks/useWorkspace';
import { CitationDialog } from './CitationDialog';
import { Composer } from './Composer';
import { ConversationThread } from './ConversationThread';
import { ErrorBanner } from './ErrorBanner';
import { PageBoundary } from './PageBoundary';
import { Sidebar } from './Sidebar';

const MembersPage = lazy(() => import('../pages/MembersPage'));
const ClientSourcesPage = lazy(() => import('../pages/ClientSourcesPage'));
const ProviderSettingsPage = lazy(() => import('../pages/ProviderSettingsPage'));
const SourcesPage = lazy(() => import('../pages/SourcesPage'));
const ProvidersPage = lazy(() => import('../pages/ProvidersPage'));
const ActivityPage = lazy(() => import('../pages/ActivityPage'));
const titles: Record<Page, string> = {
  chat: 'Ask your workspace',
  sources: 'Connected sources',
  providers: 'Models & providers',
  activity: 'Activity',
  members: 'Members & invitations',
};

export function WorkspaceShell({
  session,
  sessionKey,
  client,
  signOut,
}: {
  session: Session;
  sessionKey: string;
  client: ApiClient;
  signOut: () => Promise<void>;
}) {
  const [page, setPage] = useState<Page>('chat');
  const [error, setError] = useState('');
  const source = useRef('');
  const workspace = useWorkspace(client, sessionKey, setError);
  const chat = useChat(client, workspace.refresh, setError);
  const citation = useCitation(client, chat.active, setError);
  const openConversation = (id: string) => {
    if (!chat.busy) {
      setPage('chat');
      citation.close();
      void chat.openConversation(id);
    }
  };
  const newConversation = () => {
    if (!chat.busy) {
      setPage('chat');
      citation.close();
      chat.newConversation();
    }
  };
  const submit = useCallback(
    (text: string, sources: string[]) => {
      setPage('chat');
      return chat.submit(text, sources);
    },
    [chat.submit],
  );
  const send = useCallback(
    (text: string) => {
      const id = source.current;
      const valid = workspace.grants.some((g) => g.active && g.selected && g.connection_id === id);
      void submit(text, valid ? [id] : []);
    },
    [submit, workspace.grants],
  );
  const feedback = useCallback(
    (id: string, rating: 'helpful' | 'unhelpful') => {
      client
        .request(`/messages/${id}/feedback`, 'POST', { rating })
        .then(() => chat.setStage('Feedback saved'))
        .catch((reason) => setError(errorMessage(reason)));
    },
    [client, chat.setStage],
  );
  const logout = () => {
    signOut().catch((reason) => setError(errorMessage(reason)));
  };
  return (
    <div className="app-shell">
      <a className="skip-link" href="#workspace-main">
        Skip to main content
      </a>
      <Sidebar
        session={session}
        page={page}
        setPage={setPage}
        conversations={workspace.conversations}
        grants={workspace.grants}
        active={chat.active}
        busy={chat.busy}
        openConversation={openConversation}
        newConversation={newConversation}
        signOut={logout}
      />
      <main className="main" id="workspace-main" tabIndex={-1}>
        <header className="topbar">
          <div>
            <span>Workspace</span>
            <span className="slash">/</span>
            <strong>{titles[page]}</strong>
          </div>
          <span className="demo-indicator">
            <span /> {session.mode === 'development_mock' ? 'Development demo' : session.workspace.name}
          </span>
        </header>
        <ErrorBanner message={error} dismiss={() => setError('')} />
        <Activity mode={page === 'chat' ? 'visible' : 'hidden'}>
          <ConversationThread
            turns={chat.turns}
            busy={chat.busy}
            stage={chat.stage}
            hasSource={workspace.grants.some((g) => g.active && g.selected)}
            send={send}
            deleteActive={chat.deleteActive}
            showCitation={citation.open}
            feedback={feedback}
          />
          <Composer
            grants={workspace.grants}
            models={workspace.models}
            busy={chat.busy}
            requestId={chat.requestId}
            submit={submit}
            cancel={chat.cancel}
            onSourceChange={(value) => {
              source.current = value;
            }}
          />
        </Activity>
        {page !== 'chat' ? (
          <PageBoundary key={page}>
            <Suspense
              fallback={
                <div className="page-content" role="status">
                  Loading workspace page…
                </div>
              }
            >
              {page === 'sources' && session.mode !== 'development_mock' ? (
                <ClientSourcesPage client={client} session={session} refresh={workspace.refresh} />
              ) : page === 'sources' ? (
                <SourcesPage
                  client={client}
                  grants={workspace.grants}
                  refresh={workspace.refresh}
                  setError={setError}
                />
              ) : session.user.role === 'admin' ? (
                page === 'members' ? (<MembersPage client={client} session={session} />) : page === 'providers' ? (
                  session.mode === 'development_mock' ? <ProvidersPage client={client} /> : <ProviderSettingsPage client={client} />
                ) : (
                  <ActivityPage client={client} />
                )
              ) : null}
            </Suspense>
          </PageBoundary>
        ) : null}
        <span className="sr-only" aria-live="polite">
          {chat.stage === 'Feedback saved' ? chat.stage : ''}
        </span>
      </main>
      {citation.citation || citation.loading ? (
        <CitationDialog citation={citation.citation} close={citation.close} />
      ) : null}
    </div>
  );
}
