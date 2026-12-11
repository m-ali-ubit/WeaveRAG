import { ArrowUp, Database, ShieldCheck, Sparkles, Square } from 'lucide-react';
import { useRef, useState } from 'react';
import type { Grant, Schema } from '../api/types';
interface Props {
  grants: Grant[];
  models: Schema<'ModelView'>[];
  busy: boolean;
  requestId: string;
  submit: (text: string, sources: string[]) => Promise<boolean>;
  cancel: () => void;
  onSourceChange: (source: string) => void;
}
export function Composer({ grants, models, busy, requestId, submit, cancel, onSourceChange }: Props) {
  const [question, setQuestion] = useState('');
  const [selectedSource, setSelectedSource] = useState('');
  const validSource = grants.some((g) => g.active && g.selected && g.connection_id === selectedSource)
    ? selectedSource
    : '';
  const textarea = useRef<HTMLTextAreaElement>(null);
  const send = async () => {
    const submitted = question;
    if (await submit(submitted, validSource ? [validSource] : []))
      setQuestion((current) => (current === submitted ? '' : current));
  };
  return (
    <div className="composer-area">
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <textarea
          ref={textarea}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a question about your workspace…"
          aria-label="Your question"
          maxLength={4000}
          rows={2}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              send();
            }
          }}
        />
        <div className="composer-bottom">
          <div className="composer-options">
            <label>
              <Database size={14} />
              <select
                aria-label="Source filter"
                value={validSource}
                onChange={(e) => {
                  setSelectedSource(e.target.value);
                  onSourceChange(e.target.value);
                }}
              >
                <option value="">Workspace document source</option>
                {grants
                  .filter((g) => g.active && g.selected)
                  .map((g) => (
                    <option value={g.connection_id} key={g.id}>
                      {g.name}
                    </option>
                  ))}
              </select>
            </label>
            <span className="option-divider" />
            <label>
              <Sparkles size={14} />
              <select aria-label="Generation model">
                {models.length ? models.map(m => <option key={m.id}>{m.name}</option>) : <option>No active AI provider</option>}
              </select>
            </label>
          </div>
          {busy ? (
            <button
              type="button"
              className="send"
              aria-label="Cancel request"
              disabled={!requestId}
              onClick={cancel}
            >
              <Square size={15} fill="currentColor" />
            </button>
          ) : (
            <button type="submit" className="send" aria-label="Send question" disabled={!question.trim() || !models.length || !grants.some(g => g.active && g.selected)}>
              <ArrowUp size={20} />
            </button>
          )}
        </div>
      </form>
      <div className="composer-caption">
        <span>
          <ShieldCheck size={12} /> Grounded in your accessible sources. Always check the evidence.
        </span>
        <span>
          Enter to send <span className="key">↵</span>
        </span>
      </div>
    </div>
  );
}
