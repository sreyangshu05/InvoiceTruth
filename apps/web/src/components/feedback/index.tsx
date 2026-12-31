// InvoiceTruth Feedback State Components
//
// P05-020 — Application-Wide Loading, Empty, Error & Success States
//
// STATUS: Implemented against the existing frontend foundation.
//

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center">
      <h2 className="text-[18px] font-bold text-[var(--color-text)]">{title}</h2>
      {description && (
        <p className="mt-2 max-w-md text-[14px] text-[var(--color-text-secondary)] leading-normal">
          {description}
        </p>
      )}
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}

export function ErrorState({
  title,
  description,
  onRetry,
}: {
  title: string;
  description?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center">
      <h2 className="text-[18px] font-bold text-[var(--color-blocking-text)]">{title}</h2>
      {description && (
        <p className="mt-2 max-w-md text-[14px] text-[var(--color-text-secondary)] leading-normal">
          {description}
        </p>
      )}
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-6 inline-flex items-center gap-2 rounded-[var(--radius-md)] bg-[var(--color-action)] px-3 py-2 font-semibold text-[var(--color-action-text)] hover:bg-[var(--color-action-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] transition-colors"
        >
          <span>Try again</span>
        </button>
      )}
    </div>
  );
}

export function SuccessState({ title, description }: { title: string; description?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center">
      <h2 className="text-[18px] font-bold text-[var(--color-verified-text)]">{title}</h2>
      {description && (
        <p className="mt-2 max-w-md text-[14px] text-[var(--color-text-secondary)] leading-normal">
          {description}
        </p>
      )}
    </div>
  );
}

export function LoadingState({ label = "Loading" }: { label?: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-label={label}
      className="flex flex-col items-center justify-center py-12 text-[var(--color-text-secondary)]"
    >
      <div className="w-8 h-8 border-3 border-[var(--color-border)] border-t-[var(--color-action)] rounded-full animate-[spin_1s_linear_infinite]" />
      <p className="mt-3 text-[14px]">{label}</p>
    </div>
  );
}
