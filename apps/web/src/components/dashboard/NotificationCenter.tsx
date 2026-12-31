// InvoiceTruth Notification Center Component
//
// P05-017 — Notification Center & Notification Interface Foundation
//
// STATUS: Implemented against the existing frontend foundation.
//
// A missing feed is not the same as an empty inbox. Do not imply notifications
// have been checked until a tenant-scoped backend notification API exists.
//

export function NotificationCenter() {
  return (
    <section
      className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
      aria-labelledby="notification-center-heading"
    >
      <h2
        id="notification-center-heading"
        className="mb-3 text-[14px] font-semibold text-[var(--color-text)]"
      >
        Notifications
      </h2>
      <p className="py-6 text-center text-sm text-[var(--color-text-secondary)]" role="status">
        Notifications are unavailable because no notification feed is configured.
      </p>
    </section>
  );
}
