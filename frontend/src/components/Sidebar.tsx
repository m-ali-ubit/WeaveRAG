import { useEffect, useRef, useState } from 'react';
import {
  ChevronDown,
  History,
  X,
  Database,
  Layers3,
  LogOut,
  MessageSquare,
  Plus,
  Settings2,
  ShieldCheck,
} from 'lucide-react';
import type { Conversation, Grant, Page, Session } from '../api/types';
import { Wordmark } from './Wordmark';

interface Props {
  session: Session;
  page: Page;
  setPage: (page: Page) => void;
  conversations: Conversation[];
  grants: Grant[];
  active: string | null;
  busy: boolean;
  openConversation: (id: string) => void;
  newConversation: () => void;
  signOut: () => void;
}
export function Sidebar({
  session,
  page,
  setPage,
  conversations,
  grants,
  active,
  busy,
  openConversation,
  newConversation,
  signOut,
}: Props) {
  const [historyOpen, setHistoryOpen] = useState(false);
  const historyDialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = historyDialog.current;
    if (historyOpen && !dialog?.open) dialog?.showModal();
    if (!historyOpen && dialog?.open) dialog.close();
  }, [historyOpen]);
  useEffect(() => {
    const wide = window.matchMedia('(min-width: 761px)');
    const closeOnDesktop = () => {
      if (wide.matches) setHistoryOpen(false);
    };
    wide.addEventListener('change', closeOnDesktop);
    return () => wide.removeEventListener('change', closeOnDesktop);
  }, []);
  const conversationTitle = (c: Conversation, i: number) =>
    c.title === 'New conversation' ? `Conversation ${conversations.length - i}` : c.title;
  return (
    <aside className="sidebar">
      <Wordmark />
      <div className="workspace">
        <span className="workspace-icon">W</span>
        <span>
          <strong>{session.workspace.name}</strong>
          <small>Private instance</small>
        </span>
        <ChevronDown size={14} />
      </div>
      <button
        title="New conversation"
        aria-label="New conversation"
        className="new-chat"
        disabled={busy}
        onClick={newConversation}
      >
        <Plus size={17} /> New conversation <span>＋</span>
      </button>
      <div className="nav-label">WORKSPACE</div>
      <nav aria-label="Main navigation">
        <button
          title="Ask your workspace"
          aria-label="Ask your workspace"
          aria-current={page === 'chat' ? 'page' : undefined}
          className={page === 'chat' ? 'selected' : ''}
          onClick={() => setPage('chat')}
        >
          <MessageSquare size={17} /> Ask your workspace
        </button>
        <button
          title="Connected sources"
          aria-label="Connected sources"
          aria-current={page === 'sources' ? 'page' : undefined}
          className={page === 'sources' ? 'selected' : ''}
          onClick={() => setPage('sources')}
        >
          <Database size={17} /> Connected sources{' '}
          <span className="nav-count">{grants.filter((g) => g.active).length}</span>
        </button>
        {session.user.role === 'admin' && (
          <>
            <button title="Members & invitations" aria-label="Members & invitations" aria-current={page === 'members' ? 'page' : undefined} className={page === 'members' ? 'selected' : ''} onClick={() => setPage('members')}><ShieldCheck size={17} /> Members & invitations</button>
            <button
              title="Models & providers"
              aria-label="Models & providers"
              aria-current={page === 'providers' ? 'page' : undefined}
              className={page === 'providers' ? 'selected' : ''}
              onClick={() => setPage('providers')}
            >
              <Settings2 size={17} /> Models & providers
            </button>
            <button
              title="Activity"
              aria-label="Activity"
              aria-current={page === 'activity' ? 'page' : undefined}
              className={page === 'activity' ? 'selected' : ''}
              onClick={() => setPage('activity')}
            >
              <Layers3 size={17} /> Activity
            </button>
          </>
        )}
      </nav>
      <button
        className="history-trigger"
        title="Conversation history"
        aria-label="Conversation history"
        aria-haspopup="dialog"
        aria-expanded={historyOpen}
        onClick={() => setHistoryOpen(true)}
      >
        <History size={20} aria-hidden="true" />
      </button>
      <dialog
        ref={historyDialog}
        className="history-dialog"
        aria-labelledby="history-title"
        onKeyDown={(event) => {
          if (event.key !== 'Tab') return;
          const controls = [...event.currentTarget.querySelectorAll<HTMLButtonElement>('button:not(:disabled)')];
          const first = controls[0];
          const last = controls.at(-1);
          if (event.shiftKey && document.activeElement === first) {
            event.preventDefault();
            last?.focus();
          } else if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault();
            first?.focus();
          }
        }}
        onCancel={() => setHistoryOpen(false)}
        onClose={() => setHistoryOpen(false)}
        onClick={(event) => {
          if (event.target === event.currentTarget) setHistoryOpen(false);
        }}
      >
        <section className="history-panel">
          <header>
            <div>
              <span className="eyebrow">YOUR WORKSPACE</span>
              <h2 id="history-title">Conversation history</h2>
            </div>
            <button aria-label="Close history" onClick={() => setHistoryOpen(false)} autoFocus>
              <X size={20} />
            </button>
          </header>
          <p className="history-description">
            Pick up where you left off. Source access is checked when you reopen a conversation.
          </p>
          <div className="history-list">
            {conversations.length ? (
              conversations.map((c, i) => (
                <button
                  key={c.id}
                  disabled={busy}
                  aria-current={active === c.id ? 'true' : undefined}
                  onClick={() => {
                    setHistoryOpen(false);
                    openConversation(c.id);
                  }}
                >
                  <MessageSquare size={18} aria-hidden="true" />
                  <span>{conversationTitle(c, i)}</span>
                </button>
              ))
            ) : (
              <p>Your conversations will appear here after your first question.</p>
            )}
          </div>
          {busy && <p role="status">Finish or cancel your current answer to switch conversations.</p>}
        </section>
      </dialog>
      <div className="nav-label recent-label">RECENT CONVERSATIONS</div>
      <div className="recent">
        {conversations.length ? (
          conversations.map((c, i) => (
            <button
              key={c.id}
              className={active === c.id && page === 'chat' ? 'active' : ''}
              disabled={busy}
              onClick={() => openConversation(c.id)}
            >
              <MessageSquare size={14} />
              <span>{conversationTitle(c, i)}</span>
            </button>
          ))
        ) : (
          <p>Your conversations will appear here.</p>
        )}
      </div>
      <div className="sidebar-bottom">
        <div className="privacy-note">
          <ShieldCheck size={17} />
          <span>
            Only what you can access.<small>Permissions checked at every answer.</small>
          </span>
        </div>
        <div className="profile">
          <span className="avatar">
            {session.user.name
              .split(' ')
              .slice(0, 2)
              .map((x) => x[0])
              .join('')}
          </span>
          <span>
            <strong>{session.user.name}</strong>
            <small>{session.user.role === 'admin' ? 'Administrator' : 'Workspace member'}</small>
          </span>
          <button title="Sign out" aria-label="Sign out" disabled={busy} onClick={signOut}>
            <LogOut size={16} />
          </button>
        </div>
      </div>
    </aside>
  );
}
