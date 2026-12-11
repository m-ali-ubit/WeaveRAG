import {
  ArrowUp,
  BookOpen,
  FileText,
  Layers3,
  MessageSquare,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
} from 'lucide-react';
import { memo, useEffect, useRef } from 'react';
import type { Turn } from '../api/types';
const starters = [
  { icon: BookOpen, label: 'Get up to speed', text: 'What are our core working hours?' },
  { icon: FileText, label: 'Find a policy', text: 'What is the purchasing approval process?' },
  { icon: Layers3, label: 'Understand a process', text: 'How do production deployments work?' },
];

interface Props {
  turns: Turn[];
  busy: boolean;
  stage: string;
  hasSource: boolean;
  send: (text: string) => void;
  deleteActive: () => void;
  showCitation: (id: string) => void;
  feedback: (id: string, rating: 'helpful' | 'unhelpful') => void;
}
export const ConversationThread = memo(function ConversationThread({
  turns,
  busy,
  stage,
  hasSource,
  send,
  deleteActive,
  showCitation,
  feedback,
}: Props) {
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth' });
  }, [turns, busy, stage]);
  return (
    <div className={`chat-scroll ${turns.length ? 'has-turns' : ''}`}>
      {!turns.length ? (
        <div className="welcome">
          <div className="welcome-symbol">
            <Sparkles size={27} strokeWidth={1.4} />
          </div>
          <span className="eyebrow">A CLEARER WAY TO WORK</span>
          <h1>What would you like to know?</h1>
          <p>Your workspace has the answers. Let’s find them together.</p>
          <div className="source-status">
            <span className={hasSource ? 'status-dot' : 'status-dot offline'} />
            {hasSource ? 'Demo workspace connected' : 'No active source selected'}
            <span className="dot-divider">·</span>
            <ShieldCheck size={13} /> Permission-aware
          </div>
          <div className="starter-grid">
            {starters.map((s) => (
              <button key={s.label} onClick={() => send(s.text)} disabled={busy}>
                <s.icon size={20} strokeWidth={1.5} />
                <strong>{s.label}</strong>
                <span>{s.text}</span>
                <ArrowUp className="starter-arrow" size={16} />
              </button>
            ))}
          </div>
          <div className="demo-context">
            <span className="tiny-tag">DEMO</span>
            <span>Answers use synthetic sample documents. No external AI calls.</span>
          </div>
        </div>
      ) : (
        <div className="thread">
          <div className="thread-toolbar">
            <span>
              <MessageSquare size={15} /> Private conversation
            </span>
            <button
              aria-label="Delete conversation"
              title="Delete conversation"
              disabled={busy}
              onClick={deleteActive}
            >
              <Trash2 size={16} />
            </button>
          </div>
          {turns.map((t) => (
            <article className="turn" key={t.request_id}>
              <div className="question-bubble">{t.question}</div>
              <div className="answer-row">
                <span className="answer-avatar">
                  <Layers3 size={18} />
                </span>
                <div className="answer-content">
                  <div className="answer-heading">
                    WeaveRAG <span>Evidence excerpts</span>
                  </div>
                  {t.unavailable ? (
                    <div className="unavailable">
                      <ShieldCheck size={18} />
                      <div>
                        <strong>This answer is no longer available.</strong>
                        <p>Access to its supporting content could not be verified.</p>
                      </div>
                    </div>
                  ) : t.answer ? (
                    <>
                      <div className="answer-text">
                        {t.answer.answer_markdown.split('\n\n').map((p, i) => (
                          <p key={i}>{p}</p>
                        ))}
                      </div>
                      {!!t.answer.citations.length && (
                        <div className="citations">
                          <small>SOURCES</small>
                          <div>
                            {t.answer.citations.map((c) => (
                              <button key={c.id} onClick={() => showCitation(c.id)}>
                                <span>{c.evidence_id.replace('E', '')}</span>
                                <FileText size={14} />
                                {c.title}
                              </button>
                            ))}
                          </div>
                        </div>
                      )}
                      {t.answer.warnings.map((w, i) => (
                        <p className="answer-warning" key={i}>
                          {w}
                        </p>
                      ))}
                      <div className="answer-actions">
                        <ShieldCheck size={13} />
                        <span>
                          {t.answer.status === 'insufficient_evidence'
                            ? 'No accessible evidence returned'
                            : 'Access verified'}
                        </span>
                        <button
                          aria-label="Helpful answer"
                          onClick={() => feedback(t.answer!.message_id, 'helpful')}
                        >
                          <ThumbsUp size={14} />
                        </button>
                        <button
                          aria-label="Unhelpful answer"
                          onClick={() => feedback(t.answer!.message_id, 'unhelpful')}
                        >
                          <ThumbsDown size={14} />
                        </button>
                      </div>
                    </>
                  ) : t.state === 'running' && busy ? (
                    <div className="thinking" role="status">
                      <span className="pulse" />
                      {stage}
                    </div>
                  ) : (
                    <p className="answer-warning">
                      {t.state === 'cancelled'
                        ? 'Request cancelled.'
                        : 'This request did not produce an answer.'}
                    </p>
                  )}
                </div>
              </div>
            </article>
          ))}
          <div ref={bottom} />
        </div>
      )}
    </div>
  );
});
