import type { ReactNode } from "react";

import { IconDocuments, IconHome, IconCreditCard, IconSearch, IconLink } from "@/components/icons";
import type { Permission } from "@/lib/permissions";

export type NavItem = {
  label: string;
  href: string;
  icon: ReactNode;
  permission?: Permission | readonly Permission[];
};

export type NavGroup = { label: string; items: NavItem[] };

// This inventory contains only shipped destinations. Permission names match
// the server vocabulary; the server still authorizes every route operation.
export const NAVIGATION_GROUPS: NavGroup[] = [
  {
    label: "Workspace",
    items: [
      { label: "Overview", href: "/t/{orgSlug}/dashboard", icon: <IconHome /> },
      { label: "Notifications", href: "/t/{orgSlug}/notifications", icon: <IconHome /> },
      {
        label: "Billing",
        href: "/t/{orgSlug}/billing",
        icon: <IconCreditCard />,
        permission: ["billing.subscription.read", "billing.invoice.read", "billing.usage.read"],
      },
      {
        label: "Documents",
        href: "/t/{orgSlug}/documents",
        icon: <IconDocuments />,
        permission: "document.read",
      },
      {
        label: "EntityLink",
        href: "/t/{orgSlug}/entities",
        icon: <IconLink />,
        permission: "document.read",
      },
      {
        label: "PurchaseVerify",
        href: "/t/{orgSlug}/procurement",
        icon: <IconDocuments />,
        permission: ["document.read", "procurement.manage"],
      },
      {
        label: "DeliveryProof",
        href: "/t/{orgSlug}/deliveries",
        icon: <IconDocuments />,
        permission: ["document.read", "delivery.capture", "delivery.manage"],
      },
      {
        label: "DiscrepancyIQ",
        href: "/t/{orgSlug}/discrepancyiq",
        icon: <IconSearch />,
        permission: [
          "discrepancy.read",
          "discrepancy.detect",
          "discrepancy.investigate",
          "discrepancy.configure",
          "discrepancy.manage",
        ],
      },
      {
        label: "WorkflowFlow",
        href: "/t/{orgSlug}/workflows",
        icon: <IconSearch />,
        permission: [
          "workflow.read",
          "workflow.configure",
          "workflow.execute",
          "workflow.manage",
          "approval.read",
        ],
      },
      {
        label: "EvidenceVault",
        href: "/t/{orgSlug}/evidence",
        icon: <IconDocuments />,
        permission: [
          "evidence.read",
          "evidence.register",
          "evidence.manage",
          "evidence.verify",
          "evidence.export",
          "retention.read",
          "legal_hold.read",
          "audit.read",
        ],
      },
      {
        label: "BusinessPulse",
        href: "/t/{orgSlug}/business-pulse",
        icon: <IconSearch />,
        permission: [
          "analytics.dashboard.read",
          "analytics.financial.read",
          "analytics.procurement.read",
          "analytics.delivery.read",
          "analytics.report.read",
          "analytics.insight.read",
        ],
      },
      {
        label: "IntegrationHub",
        href: "/t/{orgSlug}/integrations",
        icon: <IconLink />,
        permission: ["integration.read", "integration.manage"],
      },
      {
        label: "Payments",
        href: "/t/{orgSlug}/payments",
        icon: <IconCreditCard />,
        permission: "payments.dashboard.view",
      },
      {
        label: "PayMatch operations",
        href: "/t/{orgSlug}/payments/operations",
        icon: <IconCreditCard />,
        permission: ["financial.read", "financial.adjust", "reconciliation.decide", "audit.read"],
      },
      {
        label: "Reconciliation",
        href: "/t/{orgSlug}/payments/reconciliation",
        icon: <IconSearch />,
        permission: "reconciliation.run",
      },
      {
        label: "Matching",
        href: "/t/{orgSlug}/payments/matching",
        icon: <IconLink />,
        permission: "discrepancy.investigate",
      },
    ],
  },
  {
    label: "Administration",
    items: [
      {
        label: "Team & Members",
        href: "/t/{orgSlug}/team-members",
        icon: <IconHome />,
        permission: ["membership.read", "membership.manage"],
      },
    ],
  },
];
