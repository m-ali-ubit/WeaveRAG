import { X } from 'lucide-react';
export function ErrorBanner({ message, dismiss }: { message: string; dismiss: () => void }) {
  return message ? (
    <div className="error error-banner" role="alert">
      {message}
      <button aria-label="Dismiss error" onClick={dismiss}>
        <X size={16} />
      </button>
    </div>
  ) : null;
}
