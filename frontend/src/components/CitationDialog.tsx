import { FileText, ShieldCheck, X } from 'lucide-react';
import type { Schema } from '../api/types';
export function CitationDialog({
  citation,
  close,
}: {
  citation: Schema<'CitationView'> | null;
  close: () => void;
}) {
  return (
    <div className="modal-backdrop" onClick={() => close()}>
      <section
        className="citation-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Source evidence"
        onClick={(e) => e.stopPropagation()}
        onKeyDown={(e) => {
          if (e.key === 'Escape') close();
          if (e.key === 'Tab') {
            e.preventDefault();
            e.currentTarget.querySelector<HTMLButtonElement>('button')?.focus();
          }
        }}
      >
        <button className="modal-close" aria-label="Close citation" autoFocus onClick={() => close()}>
          <X size={19} />
        </button>
        {citation ? (
          <>
            <span className="eyebrow">VERIFIED SOURCE EVIDENCE</span>
            <h2>{citation.title}</h2>
            <div className="citation-meta">
              <FileText size={15} /> {citation.locator}
              <span>·</span>Demo workspace
            </div>
            <blockquote>{citation.excerpt}</blockquote>
            <p>
              <ShieldCheck size={15} /> Source access was rechecked before opening this excerpt.
            </p>
          </>
        ) : (
          <p role="status">Loading source evidence…</p>
        )}
      </section>
    </div>
  );
}
