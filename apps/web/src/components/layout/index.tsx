// InvoiceTruth Layout Components
//
// P05-002 — Application Layout Hierarchy & Page Composition Architecture
//
// STATUS: Implemented against the existing frontend foundation.
//

import { Link, useLocation } from "react-router";
import React from "react";

import { IconHome } from "@/components/icons";
import { useAuth } from "@/contexts/useAuth";

type BreadcrumbItem = {
  label: string;
  to?: string;
};

const routeLabels: Record<string, string> = {
  dashboard: "Overview",
  "team-members": "Team members",
  account: "Account",
  notifications: "Notifications",
  billing: "Billing",
  subscription: "Subscription",
  history: "Billing history",
  usage: "Usage",
  pricing: "Pricing",
  entities: "EntityLink",
  review: "Review",
  procurement: "Purchase verification",
  deliveries: "Delivery proof",
  discrepancyiq: "Discrepancies",
  workflows: "Workflows",
  evidence: "Evidence vault",
  "business-pulse": "Business pulse",
  integrations: "Integrations",
  documents: "DocumentHub",
  trash: "Trash",
  ocr: "TruthOCR",
  text: "Extracted text",
  classification: "Classification review",
  extraction: "Extraction review",
  validation: "Validation review",
  payments: "PayMatch",
  operations: "Operations",
  obligations: "Payment obligations",
  records: "Payment records",
  reconciliation: "Reconciliation",
  matching: "Matching",
  investigation: "Investigation",
  exceptions: "Exceptions",
  settlement: "Settlement",
  accounts: "Financial accounts",
  "bank-statements": "Bank statements",
  new: "New",
};

export function resolvePageBreadcrumb(pathname: string): BreadcrumbItem[] {
  const match = pathname.match(/^\/t\/([^/]+)(?:\/(.*))?$/);
  if (!match) return [];
  const orgSlug = decodeURIComponent(match[1]);
  const parts = (match[2] ?? "").split("/").filter(Boolean);
  const items: BreadcrumbItem[] = [
    { label: orgSlug, to: `/t/${encodeURIComponent(orgSlug)}/dashboard` },
  ];
  let currentPath = `/t/${encodeURIComponent(orgSlug)}`;
  for (let index = 0; index < parts.length; index += 1) {
    const part = parts[index];
    currentPath += `/${encodeURIComponent(part)}`;
    const isId = /^[0-9a-f]{8}-[0-9a-f-]{27,}$/i.test(part);
    const isDynamic = isId || (index > 0 && /^[A-Za-z0-9_-]{20,}$/.test(part));
    if (isDynamic) {
      if (index === parts.length - 1) {
        items.push({ label: "Details" });
      } else {
        const parent = parts[index - 1];
        const label =
          parent === "documents" ? "Document" : parent === "entities" ? "Entity" : "Record";
        items.push({ label, to: currentPath });
      }
      continue;
    }
    const label =
      routeLabels[part] ?? part.replaceAll("-", " ").replace(/^./, (c) => c.toUpperCase());
    const isLast = index === parts.length - 1;
    items.push({ label, ...(isLast ? {} : { to: currentPath }) });
  }

  return items;
}

export function Breadcrumb({ items }: { items: BreadcrumbItem[] }) {
  if (items.length === 0) {
    return null;
  }

  return (
    <nav
      aria-label="Breadcrumb"
      className="flex items-center gap-1 text-[12px] text-[var(--color-text-muted)]"
    >
      <ol className="flex flex-wrap items-center gap-1">
        {items.map((item, index) => {
          const isLast = index === items.length - 1;
          return item.to ? (
            <li key={`${item.label}-${index}`} className="flex items-center gap-1">
              <Link
                to={item.to}
                className="rounded-sm hover:text-[var(--color-action)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
              >
                {item.label}
              </Link>
              {!isLast && (
                <span className="mx-1" aria-hidden="true">
                  &rsaquo;
                </span>
              )}
            </li>
          ) : (
            <li
              key={`${item.label}-${index}`}
              aria-current="page"
              className="font-medium text-[var(--color-text)]"
            >
              {item.label}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
      <div>
        <h1 className="text-[20px] font-bold text-[var(--color-text)] leading-tight">{title}</h1>
        {description && (
          <p className="mt-1 text-[14px] text-[var(--color-text-secondary)] leading-normal">
            {description}
          </p>
        )}
      </div>
      {actions && <div className="flex items-center gap-3">{actions}</div>}
    </div>
  );
}

export function PageActions({ children }: { children: React.ReactNode }) {
  return <div className="flex items-center gap-3">{children}</div>;
}

export function PageFrame({
  breadcrumb,
  title,
  description,
  actions,
  children,
}: {
  breadcrumb?: BreadcrumbItem[];
  title: string;
  description?: string;
  actions?: React.ReactNode;
  children?: React.ReactNode;
}) {
  const location = useLocation();
  const resolvedBreadcrumb = breadcrumb ?? resolvePageBreadcrumb(location.pathname);
  return (
    <div className="flex flex-col gap-6">
      {resolvedBreadcrumb.length > 0 && (
        <div className="mt-2">
          <Breadcrumb items={resolvedBreadcrumb} />
        </div>
      )}
      <PageHeader title={title} description={description} actions={actions} />
      {children}
    </div>
  );
}

export function PublicLayout({ children }: { children: React.ReactNode }) {
  const { signOut } = useAuth();

  return (
    <div className="min-h-screen bg-[var(--color-canvas)] flex flex-col">
      <header
        className="flex items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-surface)] px-[var(--page-gutter)]"
        style={{ height: "var(--header-height)" }}
      >
        <Link to="/" className="font-bold text-[var(--color-text)]">
          InvoiceTruth
        </Link>
        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={signOut}
            className="inline-flex items-center gap-2 rounded-[var(--radius-md)] bg-[var(--color-action)] px-3 py-2 font-semibold text-[var(--color-action-text)] hover:bg-[var(--color-action-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] transition-colors"
          >
            <IconHome className="w-4 h-4" />
            <span>Sign out</span>
          </button>
        </div>
      </header>
      <main className="flex-1 flex items-center justify-center p-[var(--page-gutter)]">
        {children}
      </main>
    </div>
  );
}

export function AuthenticatedLayout({
  children,
  breadcrumb,
  title,
  description,
  actions,
}: {
  children: React.ReactNode;
  breadcrumb?: BreadcrumbItem[];
  title: string;
  description?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="min-h-screen bg-[var(--color-canvas)] flex flex-col lg:flex-row">
      <aside className="hidden lg:block w-[248px] border-r border-[var(--color-border)] bg-[var(--color-surface)]">
        <div className="p-4">Sidebar placeholder</div>
      </aside>
      <div className="flex-1 flex flex-col">
        <header
          className="flex items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-surface)] px-[var(--page-gutter)]"
          style={{ height: "var(--header-height)" }}
        >
          <div className="flex items-center gap-4">
            <Link to="/" className="font-bold text-[var(--color-text)]">
              InvoiceTruth
            </Link>
          </div>
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="inline-flex items-center gap-2 rounded-[var(--radius-md)] bg-[var(--color-action)] px-3 py-2 font-semibold text-[var(--color-action-text)] hover:bg-[var(--color-action-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] transition-colors"
            >
              <IconHome className="w-4 h-4" />
              <span>Menu</span>
            </button>
          </div>
        </header>
        <main className="flex-1 p-[var(--page-gutter)] lg:p-[24px] overflow-y-auto">
          <PageFrame
            breadcrumb={breadcrumb}
            title={title}
            description={description}
            actions={actions}
          />
          {children}
        </main>
      </div>
    </div>
  );
}
