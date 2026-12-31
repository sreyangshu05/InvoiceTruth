// InvoiceTruth Updated Router
//
// P05-009 — Authenticated Route Architecture & Permission-Aware Navigation
// P11-032 through P11-035 — PayMatch Frontend Routes
//
// STATUS: Implemented against the existing frontend foundation.
//
// Routes:
//   /login — Public (unauthenticated)
//   /t/:orgSlug/dashboard — Authenticated dashboard
//   /t/:orgSlug/* — Authenticated, organization-scoped
//   * — Not found
//
// Frontend route protection is for user experience only. Every backend
// operation independently enforces authentication, membership and
// authorization.
//

import { createBrowserRouter, Outlet } from "react-router";

import { AppShell } from "@/components/shell/AppShell";
import { DashboardPage } from "@/pages/dashboard";
import { HomePage } from "@/routes/HomePage";
import { LoginPage } from "@/routes/LoginPage";
import { EmailVerificationPage } from "@/routes/EmailVerificationPage";
import { InvitationAcceptPage } from "@/routes/InvitationAcceptPage";
import { TeamMembersPage } from "@/pages/team-members/TeamMembersPage";
import { NotFoundPage } from "@/routes/NotFoundPage";
import { OrganizationOnboardingPage } from "@/routes/OrganizationOnboardingPage";
import {
  DocumentDetailPage,
  DocumentHubPage,
  DocumentTrashPage,
} from "@/pages/documenthub/DocumentHubPage";
import {
  OCRProcessingPage,
  OCRTextViewerPage,
  ExtractionReviewPage,
  ClassificationReviewPage,
  ValidationReviewPage,
} from "@/pages/truthocr";
import { PayMatchDashboardPage } from "@/pages/paymatch/PayMatchDashboardPage";
import { PaymentManagementPage } from "@/pages/paymatch/PaymentManagementPage";
import { BankStatementReconciliationPage } from "@/pages/paymatch/BankStatementReconciliationPage";
import { MatchingInvestigationPage } from "@/pages/paymatch/MatchingInvestigationPage";
import { PaymentRecordPage } from "@/pages/paymatch/PaymentRecordPage";
import { PaymentObligationsPage } from "@/pages/paymatch/PaymentObligationsPage";
import { BankStatementDetailPage } from "@/pages/paymatch/BankStatementDetailPage";
import { FinancialAccountsPage } from "@/pages/paymatch/FinancialAccountsPage";
import { AccountPage } from "@/pages/account/AccountPage";
import { AdminControlPage } from "@/pages/admincontrol/AdminControlPage";
import { AdminControlShell } from "@/pages/admincontrol/AdminControlShell";
import {
  EntityDetailPage,
  EntityDirectoryPage,
  EntityReviewPage,
} from "@/pages/entitylink/EntityLinkPages";
import { PurchaseVerifyPage } from "@/pages/purchaseverify/PurchaseVerifyPage";
import { DeliveryProofPage } from "@/pages/deliveryproof/DeliveryProofPage";
import { PayMatchOperationsPage } from "@/pages/paymatch/PayMatchOperationsPage";
import { DiscrepancyIQPage } from "@/pages/discrepancyiq/DiscrepancyIQPage";
import { WorkflowFlowPage } from "@/pages/workflowflow/WorkflowFlowPage";
import { EvidenceVaultPage } from "@/pages/evidencevault/EvidenceVaultPage";
import { BusinessPulsePage } from "@/pages/businesspulse/BusinessPulsePage";
import { IntegrationHubPage } from "@/pages/integrationhub/IntegrationHubPage";
import { IntegrationOAuthCallbackPage } from "@/pages/integrationhub/IntegrationOAuthCallbackPage";
import { NotificationSettingsPage } from "@/pages/NotificationSettingsPage";
import {
  BillingDashboardPage,
  BillingHistoryPage,
  PricingPage,
  SubscriptionManagementPage,
  UsageDashboardPage,
} from "@/pages/billing";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <Outlet />,
    children: [
      { index: true, element: <HomePage /> },
      { path: "login", element: <LoginPage /> },
      { path: "verify-email", element: <EmailVerificationPage /> },
      { path: "invitations/accept", element: <InvitationAcceptPage /> },
      { path: "organizations/new", element: <OrganizationOnboardingPage /> },
      { path: "integrations/oauth/callback", element: <IntegrationOAuthCallbackPage /> },
      {
        path: "admin-control",
        element: <AdminControlShell />,
        children: [{ index: true, element: <AdminControlPage /> }],
      },
      {
        path: "t/:orgSlug",
        element: <AppShell />,
        children: [
          { index: true, element: <DashboardPage /> },
          { path: "dashboard", element: <DashboardPage /> },
          { path: "team-members", element: <TeamMembersPage /> },
          { path: "account", element: <AccountPage /> },
          { path: "notifications", element: <NotificationSettingsPage /> },
          { path: "billing", element: <BillingDashboardPage /> },
          { path: "billing/subscription", element: <SubscriptionManagementPage /> },
          { path: "billing/history", element: <BillingHistoryPage /> },
          { path: "billing/usage", element: <UsageDashboardPage /> },
          { path: "billing/pricing", element: <PricingPage /> },
          { path: "entities", element: <EntityDirectoryPage /> },
          { path: "entities/review", element: <EntityReviewPage /> },
          { path: "entities/:entityId", element: <EntityDetailPage /> },
          { path: "procurement", element: <PurchaseVerifyPage /> },
          { path: "deliveries", element: <DeliveryProofPage /> },
          { path: "discrepancyiq", element: <DiscrepancyIQPage /> },
          { path: "workflows", element: <WorkflowFlowPage /> },
          { path: "evidence", element: <EvidenceVaultPage /> },
          { path: "business-pulse", element: <BusinessPulsePage /> },
          { path: "integrations", element: <IntegrationHubPage /> },
          { path: "documents", element: <DocumentHubPage /> },
          { path: "documents/trash", element: <DocumentTrashPage /> },
          { path: "documents/:documentId", element: <DocumentDetailPage /> },
          { path: "documents/:documentId/ocr", element: <OCRProcessingPage /> },
          { path: "documents/:documentId/ocr/text", element: <OCRTextViewerPage /> },
          {
            path: "documents/:documentId/ocr/classification",
            element: <ClassificationReviewPage />,
          },
          { path: "documents/:documentId/ocr/extraction", element: <ExtractionReviewPage /> },
          { path: "documents/:documentId/ocr/validation", element: <ValidationReviewPage /> },
          // PayMatch Routes
          { path: "payments", element: <PayMatchDashboardPage /> },
          { path: "payments/operations", element: <PayMatchOperationsPage /> },
          { path: "payments/obligations", element: <PaymentObligationsPage /> },
          { path: "payments/obligations/new", element: <PaymentObligationsPage /> },
          { path: "payments/obligations/:obligationId", element: <PaymentObligationsPage /> },
          { path: "payments/records", element: <PaymentManagementPage /> },
          { path: "payments/records/new", element: <PaymentRecordPage /> },
          { path: "payments/records/:paymentId", element: <PaymentRecordPage /> },
          { path: "payments/reconciliation", element: <BankStatementReconciliationPage /> },
          { path: "payments/reconciliation/new", element: <BankStatementReconciliationPage /> },
          {
            path: "payments/reconciliation/:sessionId",
            element: <BankStatementReconciliationPage />,
          },
          { path: "payments/matching", element: <MatchingInvestigationPage /> },
          { path: "payments/investigation", element: <MatchingInvestigationPage /> },
          { path: "payments/exceptions", element: <MatchingInvestigationPage /> },
          { path: "payments/settlement", element: <PaymentManagementPage /> },
          { path: "payments/bank-statements/:statementId", element: <BankStatementDetailPage /> },
          { path: "payments/accounts", element: <FinancialAccountsPage /> },
          { path: "payments/accounts/new", element: <FinancialAccountsPage createMode /> },
          { path: "payments/accounts/:accountId", element: <FinancialAccountsPage /> },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);
