import { Layers3 } from 'lucide-react';
export function Wordmark({ dark = false }: { dark?: boolean }) {
  return (
    <div className={`wordmark ${dark ? 'dark' : ''}`}>
      <span className="logo">
        <Layers3 size={21} />
      </span>
      <span>
        weave<span className="wordmark-light">rag</span>
      </span>
    </div>
  );
}
