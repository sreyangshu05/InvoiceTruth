export function LoadingState({ label = "Loading" }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="p-8 text-[var(--color-text-secondary)]">
      {label}
    </div>
  );
}
