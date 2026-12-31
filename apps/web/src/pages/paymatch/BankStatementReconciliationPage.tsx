// Bank Statement & Reconciliation Workspace
//
// P11-034 — Bank Statement & Reconciliation Workspace
//
// Upload, import, categorize bank statements; run and review reconciliation.
// Uses CSS variable design system (like DashboardPage.tsx)

import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { readCsrfToken } from "@/auth";
import { apiClient } from "@/lib/api";
import { formatCurrency, formatDate } from "@/lib/format";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { Modal } from "@/components/ui/Modal";
import { Dropzone } from "@/components/ui/Dropzone";
import { LoadingState } from "@/components/LoadingState";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";

type BankStatement = {
  id: string;
  financial_account_id: string;
  financial_account_name?: string;
  statement_number: string | null;
  statement_period_start: string;
  statement_period_end: string;
  opening_balance: string;
  closing_balance: string;
  currency: string;
  import_source: string;
  import_status: string;
  import_started_at: string | null;
  import_completed_at: string | null;
  import_error: string | null;
  transaction_count: number;
  created_at: string;
};

type BankTransaction = {
  id: string;
  bank_statement_id: string;
  transaction_date: string;
  value_date: string | null;
  description: string;
  reference: string | null;
  counterparty_name: string | null;
  counterparty_account: string | null;
  direction: "debit" | "credit";
  amount: string;
  currency: string;
  running_balance: string | null;
  category_id: string | null;
  category_name: string | null;
  is_reconciled: boolean;
  matched_payment_record_id: string | null;
  matched_obligation_id: string | null;
  match_confidence: string | null;
  match_method: string | null;
  created_at: string;
};

type ReconciliationSession = {
  id: string;
  financial_account_id: string;
  financial_account_name?: string;
  statement_period_start: string;
  statement_period_end: string;
  status: string;
  total_transactions: number;
  matched_count: number;
  partial_count: number;
  unmatched_count: number;
  exception_count: number;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
};

type ReconciliationMatch = {
  id: string;
  bank_transaction_id: string;
  payment_record_id: string | null;
  payment_obligation_id: string | null;
  match_type: string;
  confidence: string;
  match_details: Record<string, unknown>;
  status: string;
  bank_transaction: BankTransaction;
  payment_record?: { id: string; payment_number: string; amount: string; currency: string };
  payment_obligation?: {
    id: string;
    obligation_number: string;
    outstanding_amount: string;
    currency: string;
  };
};

type ReconciliationException = {
  id: string;
  bank_transaction_id: string;
  exception_type: string;
  exception_reason: string;
  suggested_resolution: string | null;
  resolved: boolean;
  created_at: string;
};

type PaginatedResponse<T> = {
  records: T[];
  total: number;
  page: number;
  page_size: number;
};

type FinancialAccount = { id: string; name: string; currency: string };

function parseCsvRows(source: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  for (let index = 0; index < source.length; index += 1) {
    const char = source[index];
    if (char === '"' && source[index + 1] === '"' && quoted) {
      cell += '"';
      index += 1;
    } else if (char === '"') quoted = !quoted;
    else if (char === "," && !quoted) {
      row.push(cell.trim());
      cell = "";
    } else if ((char === "\n" || char === "\r") && !quoted) {
      if (char === "\r" && source[index + 1] === "\n") index += 1;
      row.push(cell.trim());
      cell = "";
      if (row.some(Boolean)) rows.push(row);
      row = [];
    } else cell += char;
  }
  row.push(cell.trim());
  if (row.some(Boolean)) rows.push(row);
  return rows;
}

const importStatusOptions = [
  { value: "", label: "All Statuses" },
  { value: "pending", label: "Pending" },
  { value: "processing", label: "Processing" },
  { value: "completed", label: "Completed" },
  { value: "failed", label: "Failed" },
  { value: "partial", label: "Partial" },
  { value: "rolled_back", label: "Rolled Back" },
];

const sessionStatusOptions = [
  { value: "", label: "All Statuses" },
  { value: "pending", label: "Pending" },
  { value: "running", label: "Running" },
  { value: "completed", label: "Completed" },
  { value: "failed", label: "Failed" },
];

const matchStatusOptions = [
  { value: "", label: "All" },
  { value: "auto_matched", label: "Auto Matched" },
  { value: "suggested", label: "Suggested" },
  { value: "manual_review", label: "Manual Review" },
  { value: "confirmed", label: "Confirmed" },
  { value: "rejected", label: "Rejected" },
  { value: "exception", label: "Exception" },
];

const importStatusColors: Record<string, string> = {
  pending: "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]",
  processing: "bg-[var(--color-action)]/10 text-[var(--color-action)]",
  completed: "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]",
  failed: "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]",
  partial: "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]",
  rolled_back: "bg-[var(--color-purple-surface)] text-[var(--color-purple-text)]",
};

const matchStatusColors: Record<string, string> = {
  auto_matched: "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]",
  suggested: "bg-[var(--color-action)]/10 text-[var(--color-action)]",
  manual_review: "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]",
  confirmed: "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]",
  rejected: "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]",
  exception: "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]",
};

export function BankStatementReconciliationPage() {
  const { orgSlug, sessionId } = useParams<{ orgSlug: string; sessionId?: string }>();
  const navigate = useNavigate();

  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const [activeTab, setActiveTab] = useState<"statements" | "reconciliation" | "transactions">(
    "statements",
  );

  const [statements, setStatements] = useState<PaginatedResponse<BankStatement> | null>(null);
  const [statementsLoading, setStatementsLoading] = useState(false);
  const [statementsFilters, setStatementsFilters] = useState({
    import_status: "",
    search: "",
    page: 1,
    page_size: 25,
  });

  const [sessions, setSessions] = useState<PaginatedResponse<ReconciliationSession> | null>(null);
  const [sessionsLoading, setSessionsLoading] = useState(false);
  const [sessionsFilters, setSessionsFilters] = useState({
    status: "",
    page: 1,
    page_size: 25,
  });
  const [selectedSession, setSelectedSession] = useState<ReconciliationSession | null>(null);
  const [matches, setMatches] = useState<ReconciliationMatch[]>([]);
  const [exceptions, setExceptions] = useState<ReconciliationException[]>([]);
  const [matchesLoading, setMatchesLoading] = useState(false);
  const [matchesFilters, setMatchesFilters] = useState({
    status: "",
    page: 1,
    page_size: 50,
  });

  const [transactions, setTransactions] = useState<PaginatedResponse<BankTransaction> | null>(null);
  const [transactionsLoading, setTransactionsLoading] = useState(false);
  const [transactionsFilters, setTransactionsFilters] = useState({
    is_reconciled: "",
    category_id: "",
    page: 1,
    page_size: 50,
  });

  const [toasts, setToasts] = useState<
    Array<{ id: number; message: string; type: "success" | "error" }>
  >([]);
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [sessionModalOpen, setSessionModalOpen] = useState(false);
  const [selectedAccountId, setSelectedAccountId] = useState<string>("");
  const [accounts, setAccounts] = useState<FinancialAccount[]>([]);
  const [periodStart, setPeriodStart] = useState("");
  const [periodEnd, setPeriodEnd] = useState("");

  const addToast = useCallback((message: string, type: "success" | "error" = "success") => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 4000);
  }, []);

  const fetchStatements = useCallback(async () => {
    if (!orgSlug) return;
    try {
      setStatementsLoading(true);
      const params = new URLSearchParams();
      if (statementsFilters.import_status)
        params.set("import_status", statementsFilters.import_status);
      params.set("page", statementsFilters.page.toString());
      params.set("page_size", statementsFilters.page_size.toString());

      const response = await apiClient.get<{
        statements: BankStatement[];
        total: number;
        page: number;
        page_size: number;
      }>(`/payments/bank-statements?${params.toString()}`);
      const search = statementsFilters.search.trim().toLowerCase();
      const records = response.data.statements.filter(
        (statement) =>
          !search ||
          [statement.statement_number ?? "", statement.financial_account_name ?? ""].some((value) =>
            value.toLowerCase().includes(search),
          ),
      );
      setStatements({
        records,
        total: response.data.total,
        page: response.data.page,
        page_size: response.data.page_size,
      });
    } catch (err) {
      console.error(err);
      addToast("Failed to load statements", "error");
    } finally {
      setStatementsLoading(false);
    }
  }, [
    addToast,
    orgSlug,
    statementsFilters.import_status,
    statementsFilters.page,
    statementsFilters.page_size,
    statementsFilters.search,
  ]);

  const fetchSessions = useCallback(async () => {
    if (!orgSlug) return;
    try {
      setSessionsLoading(true);
      const params = new URLSearchParams();
      if (sessionsFilters.status) params.set("status", sessionsFilters.status);
      params.set("page", sessionsFilters.page.toString());
      params.set("page_size", sessionsFilters.page_size.toString());

      const response = await apiClient.get<[ReconciliationSession[], number]>(
        `/payments/reconciliation/sessions?${params.toString()}`,
      );
      setSessions({
        records: response.data[0],
        total: response.data[1],
        page: sessionsFilters.page,
        page_size: sessionsFilters.page_size,
      });
    } catch (err) {
      console.error(err);
      addToast("Failed to load sessions", "error");
    } finally {
      setSessionsLoading(false);
    }
  }, [addToast, orgSlug, sessionsFilters.page, sessionsFilters.page_size, sessionsFilters.status]);

  const fetchMatches = useCallback(async () => {
    if (!orgSlug || !selectedSession) return;
    try {
      setMatchesLoading(true);
      const params = new URLSearchParams();
      if (matchesFilters.status) params.set("status", matchesFilters.status);
      params.set("page", matchesFilters.page.toString());
      params.set("page_size", matchesFilters.page_size.toString());

      const response = await apiClient.get<[ReconciliationMatch[], number]>(
        `/payments/reconciliation/sessions/${selectedSession.id}/matches?${params.toString()}`,
      );
      setMatches(response.data[0]);
    } catch (err) {
      console.error(err);
      addToast("Failed to load matches", "error");
    } finally {
      setMatchesLoading(false);
    }
  }, [
    addToast,
    matchesFilters.page,
    matchesFilters.page_size,
    matchesFilters.status,
    orgSlug,
    selectedSession,
  ]);

  const fetchExceptions = useCallback(async () => {
    if (!selectedSession) return;
    try {
      const response = await apiClient.get<ReconciliationException[]>(
        `/payments/reconciliation/sessions/${selectedSession.id}/exceptions?resolved=false`,
      );
      setExceptions(response.data);
    } catch (err) {
      console.error(err);
      addToast("Failed to load reconciliation exceptions", "error");
    }
  }, [addToast, selectedSession]);

  const fetchTransactions = useCallback(async () => {
    if (!orgSlug) return;
    try {
      setTransactionsLoading(true);
      const statementResponse = await apiClient.get<{ statements: BankStatement[]; total: number }>(
        "/payments/bank-statements?page=1&page_size=200",
      );
      const statementRows = statementResponse.data.statements;
      const pages = await Promise.all(
        statementRows.map(async (statement) => {
          const query = new URLSearchParams({ page: "1", page_size: "200" });
          if (transactionsFilters.is_reconciled)
            query.set("is_reconciled", transactionsFilters.is_reconciled);
          if (transactionsFilters.category_id)
            query.set("category_id", transactionsFilters.category_id);
          const result = await apiClient.get<{ transactions: BankTransaction[]; total: number }>(
            `/payments/bank-statements/${statement.id}/transactions?${query}`,
          );
          return result.data;
        }),
      );
      const allRecords = pages
        .flatMap((page) => page.transactions)
        .sort((left, right) => right.transaction_date.localeCompare(left.transaction_date));
      const records = allRecords.slice(
        (transactionsFilters.page - 1) * transactionsFilters.page_size,
        transactionsFilters.page * transactionsFilters.page_size,
      );
      const total = pages.reduce((sum, page) => sum + page.total, 0);
      setTransactions({
        records,
        total,
        page: transactionsFilters.page,
        page_size: transactionsFilters.page_size,
      });
    } catch (err) {
      console.error(err);
      addToast("Failed to load transactions", "error");
    } finally {
      setTransactionsLoading(false);
    }
  }, [
    orgSlug,
    addToast,
    transactionsFilters.category_id,
    transactionsFilters.is_reconciled,
    transactionsFilters.page,
    transactionsFilters.page_size,
  ]);

  useEffect(() => {
    void fetchStatements();
  }, [fetchStatements]);

  useEffect(() => {
    if (!orgSlug) return;
    apiClient
      .get<{ accounts: FinancialAccount[] }>("/payments/accounts?page=1&page_size=200")
      .then((response) => setAccounts(response.data.accounts))
      .catch(() => setAccounts([]));
  }, [orgSlug]);

  useEffect(() => {
    void fetchSessions();
  }, [fetchSessions]);

  useEffect(() => {
    if (sessionId === "new") {
      setActiveTab("reconciliation");
      setSessionModalOpen(true);
    } else if (sessionId) {
      setActiveTab("reconciliation");
      void apiClient
        .get<ReconciliationSession>(`/payments/reconciliation/sessions/${sessionId}`)
        .then((response) => setSelectedSession(response.data))
        .catch(() => addToast("Could not load reconciliation session.", "error"));
    }
  }, [addToast, sessionId]);

  useEffect(() => {
    if (selectedSession) void fetchMatches();
  }, [fetchMatches, selectedSession]);

  useEffect(() => {
    if (selectedSession) void fetchExceptions();
    else setExceptions([]);
  }, [fetchExceptions, selectedSession]);

  useEffect(() => {
    void fetchTransactions();
  }, [fetchTransactions, statements?.records]);

  const handleFileUpload = async (files: File[]) => {
    if (!orgSlug || !selectedAccountId || files.length === 0) return;
    if (capabilitiesLoading || !capabilities.has("financial.adjust")) {
      addToast("Your role does not have permission to upload bank statements.", "error");
      return;
    }

    const file = files[0];
    let pendingImport: { statementId: string; importId: string; rowCount: number } | null = null;
    let completionRequested = false;
    try {
      addToast("Uploading statement...", "success");
      if (!file.name.toLowerCase().endsWith(".csv"))
        throw new Error("Choose a CSV statement file.");
      const account = accounts.find((item) => item.id === selectedAccountId);
      if (!account) throw new Error("Select a financial account first.");
      const rows = parseCsvRows((await file.text()).replace(/^\uFEFF/, ""));
      if (rows.length < 2)
        throw new Error("The CSV needs a header row and at least one transaction.");
      const headers = rows[0].map((header) =>
        header
          .toLowerCase()
          .replace(/[\s-]+/g, "_")
          .trim(),
      );
      const column = (...names: string[]) => headers.findIndex((header) => names.includes(header));
      const dateIndex = column("date", "transaction_date", "posted_date");
      const descriptionIndex = column("description", "memo", "narrative", "details");
      const amountIndex = column("amount", "transaction_amount");
      const debitIndex = column("debit", "withdrawal");
      const creditIndex = column("credit", "deposit");
      if (
        dateIndex < 0 ||
        descriptionIndex < 0 ||
        (amountIndex < 0 && debitIndex < 0 && creditIndex < 0)
      ) {
        throw new Error(
          "CSV must include date, description, and amount (or debit/credit) columns.",
        );
      }
      const value = (cells: string[], index: number) =>
        index < 0 ? "" : (cells[index] ?? "").replace(/[, $]/g, "").trim();
      const transactions = rows.slice(1).map((cells) => {
        const debit = Number(value(cells, debitIndex)) || 0;
        const credit = Number(value(cells, creditIndex)) || 0;
        const rawAmount = value(cells, amountIndex);
        const parsedAmount = rawAmount ? Number(rawAmount) : debit || credit;
        const date = new Date(cells[dateIndex]);
        if (!Number.isFinite(parsedAmount) || parsedAmount === 0 || Number.isNaN(date.getTime()))
          throw new Error("A CSV row has an invalid date or zero/non-numeric amount.");
        const directionValue = value(cells, column("direction", "type")).toLowerCase();
        const direction =
          debit > 0 || parsedAmount < 0 || ["debit", "withdrawal", "out"].includes(directionValue)
            ? "debit"
            : "credit";
        return {
          transaction_date: date.toISOString(),
          description: cells[descriptionIndex]?.trim() || "Bank transaction",
          reference: cells[column("reference", "ref", "transaction_id")] || null,
          counterparty_name:
            cells[column("counterparty", "counterparty_name", "payee", "payer")] || null,
          direction,
          amount: String(Math.abs(parsedAmount)),
          currency: account.currency,
          running_balance: value(cells, column("balance", "running_balance")) || null,
        };
      });
      const dates = transactions.map((transaction) => transaction.transaction_date).sort();
      const balances = transactions
        .map((transaction) => Number(transaction.running_balance))
        .filter(Number.isFinite);
      const csrf = readCsrfToken();
      const statement = await apiClient.post<BankStatement>(
        "/payments/bank-statements",
        {
          financial_account_id: account.id,
          statement_number: file.name,
          statement_period_start: dates[0],
          statement_period_end: dates[dates.length - 1],
          opening_balance: balances.length ? String(balances[0]) : "0",
          closing_balance: balances.length ? String(balances[balances.length - 1]) : "0",
          currency: account.currency,
          import_source: "csv",
        },
        { headers: csrf ? { "X-CSRF-Token": csrf } : undefined },
      );
      const importRecord = await apiClient.post<{ id: string }>(
        `/payments/bank-statements/${statement.data.id}/import`,
        {
          bank_statement_id: statement.data.id,
          import_source: "csv",
        },
        { headers: csrf ? { "X-CSRF-Token": csrf } : undefined },
      );
      pendingImport = {
        statementId: statement.data.id,
        importId: importRecord.data.id,
        rowCount: transactions.length,
      };
      const createdTransactions = await apiClient.post<BankTransaction[]>(
        `/payments/bank-statements/${statement.data.id}/transactions`,
        transactions.map((transaction) => ({
          ...transaction,
          bank_statement_id: statement.data.id,
        })),
        { headers: csrf ? { "X-CSRF-Token": csrf } : undefined },
      );
      completionRequested = true;
      await apiClient.patch(
        `/payments/bank-statements/${statement.data.id}/import/complete`,
        {
          import_id: importRecord.data.id,
          rows_processed: transactions.length,
          rows_succeeded: createdTransactions.data.length,
          rows_failed: transactions.length - createdTransactions.data.length,
        },
        { headers: csrf ? { "X-CSRF-Token": csrf } : undefined },
      );
      setUploadModalOpen(false);
      setSelectedAccountId("");
      addToast(`Imported ${createdTransactions.data.length} transactions.`, "success");
      await fetchStatements();
    } catch (err) {
      if (pendingImport && !completionRequested) {
        const reason = err instanceof Error ? err.message : "Transaction import failed.";
        try {
          const csrf = readCsrfToken();
          await apiClient.patch(
            `/payments/bank-statements/${pendingImport.statementId}/import/complete`,
            {
              import_id: pendingImport.importId,
              rows_processed: pendingImport.rowCount,
              rows_succeeded: 0,
              rows_failed: pendingImport.rowCount,
              error: reason,
            },
            { headers: csrf ? { "X-CSRF-Token": csrf } : undefined },
          );
        } catch (completionError) {
          console.error("Could not close the failed bank statement import", completionError);
        }
      }
      addToast(err instanceof Error ? err.message : "Failed to import statement", "error");
    }
  };

  const handleRunReconciliation = async (sessionId: string) => {
    try {
      addToast("Starting reconciliation...", "success");
      const csrf = readCsrfToken();
      await apiClient.post(
        `/payments/reconciliation/sessions/${sessionId}/run`,
        {},
        { headers: csrf ? { "X-CSRF-Token": csrf } : undefined },
      );
      addToast("Reconciliation completed", "success");
      fetchSessions();
      if (selectedSession?.id === sessionId) fetchMatches();
    } catch (err) {
      addToast("Failed to run reconciliation", "error");
      console.error(err);
    }
  };

  const handleCreateSession = async () => {
    if (
      !selectedAccountId ||
      !periodStart ||
      !periodEnd ||
      !capabilities.has("reconciliation.run")
    ) {
      addToast("Select an account and statement period.", "error");
      return;
    }
    try {
      const csrf = readCsrfToken();
      const response = await apiClient.post<ReconciliationSession>(
        "/payments/reconciliation/sessions",
        {
          financial_account_id: selectedAccountId,
          statement_period_start: new Date(`${periodStart}T00:00:00Z`).toISOString(),
          statement_period_end: new Date(`${periodEnd}T23:59:59Z`).toISOString(),
        },
        { headers: csrf ? { "X-CSRF-Token": csrf } : undefined },
      );
      setSelectedSession(response.data);
      setActiveTab("reconciliation");
      navigate(`/t/${orgSlug}/payments/reconciliation/${response.data.id}`);
      setSessionModalOpen(false);
      await fetchSessions();
      addToast("Reconciliation session created.", "success");
    } catch (err) {
      addToast(
        err instanceof Error ? err.message : "Could not create reconciliation session.",
        "error",
      );
    }
  };

  const handleConfirmMatch = async (matchId: string) => {
    try {
      const csrf = readCsrfToken();
      await apiClient.post(
        `/payments/reconciliation/matches/${matchId}/confirm`,
        {},
        { headers: csrf ? { "X-CSRF-Token": csrf } : undefined },
      );
      addToast("Match confirmed", "success");
      fetchMatches();
    } catch (err) {
      addToast("Failed to confirm match", "error");
      console.error(err);
    }
  };

  const handleRejectMatch = async (matchId: string) => {
    try {
      const csrf = readCsrfToken();
      await apiClient.post(
        `/payments/reconciliation/matches/${matchId}/reject`,
        {},
        { headers: csrf ? { "X-CSRF-Token": csrf } : undefined },
      );
      addToast("Match rejected", "success");
      fetchMatches();
    } catch (err) {
      addToast("Failed to reject match", "error");
      console.error(err);
    }
  };

  if (!orgSlug) return <LoadingState label="Loading..." />;

  return (
    <div className="min-h-screen bg-[var(--color-canvas)]">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 p-[var(--page-gutter)] bg-[var(--color-surface)] border-b border-[var(--color-border)]">
        <div>
          <h1 className="text-2xl font-semibold text-[var(--color-text)]">
            Bank Statements &amp; Reconciliation
          </h1>
          <p className="text-[var(--color-text-secondary)] mt-1">
            Upload statements, categorize transactions, and reconcile payments
          </p>
        </div>
        <div className="flex items-center gap-3">
          {activeTab === "statements" && (
            <Button variant="outline" onClick={() => setUploadModalOpen(true)}>
              <svg
                className="w-4 h-4 mr-2"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                <polyline points="17 8 12 3 7 8" />
                <line x1="12" y1="3" x2="12" y2="15" />
              </svg>
              Upload Statement
            </Button>
          )}
          {activeTab === "reconciliation" &&
            selectedSession &&
            capabilities.has("reconciliation.run") && (
              <Button
                onClick={() => handleRunReconciliation(selectedSession.id)}
                disabled={matchesLoading}
              >
                <svg
                  className="w-4 h-4 mr-2"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <polygon points="5 3 19 12 5 21 5 3" />
                </svg>
                Run Reconciliation
              </Button>
            )}
          {activeTab === "reconciliation" && capabilities.has("reconciliation.run") && (
            <Button variant="outline" onClick={() => setSessionModalOpen(true)}>
              New reconciliation
            </Button>
          )}
        </div>
      </div>

      <div className="bg-[var(--color-surface)] border-b border-[var(--color-border)]">
        <nav className="flex px-[var(--page-gutter)]" aria-label="Bank statement tabs">
          <button
            onClick={() => {
              setActiveTab("statements");
              navigate(`/t/${orgSlug}/payments/reconciliation`);
            }}
            className={`px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
              activeTab === "statements"
                ? "border-[var(--color-focus)] text-[var(--color-focus)]"
                : "border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text)]"
            }`}
          >
            Bank Statements
            {statements?.total && (
              <span className="ml-2 px-2 py-0.5 text-xs rounded-full bg-[var(--color-focus)]/10 text-[var(--color-focus)]">
                {statements.total}
              </span>
            )}
          </button>
          <button
            onClick={() => {
              setActiveTab("reconciliation");
              navigate(`/t/${orgSlug}/payments/reconciliation`);
            }}
            className={`px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
              activeTab === "reconciliation"
                ? "border-[var(--color-focus)] text-[var(--color-focus)]"
                : "border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text)]"
            }`}
          >
            Reconciliation
            {sessions?.total && (
              <span className="ml-2 px-2 py-0.5 text-xs rounded-full bg-[var(--color-focus)]/10 text-[var(--color-focus)]">
                {sessions.total}
              </span>
            )}
          </button>
          <button
            onClick={() => {
              setActiveTab("transactions");
              navigate(`/t/${orgSlug}/payments/reconciliation`);
            }}
            className={`px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
              activeTab === "transactions"
                ? "border-[var(--color-focus)] text-[var(--color-focus)]"
                : "border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text)]"
            }`}
          >
            Transactions
            {transactions?.total && (
              <span className="ml-2 px-2 py-0.5 text-xs rounded-full bg-[var(--color-focus)]/10 text-[var(--color-focus)]">
                {transactions.total}
              </span>
            )}
          </button>
        </nav>
      </div>

      <div className="flex-1 overflow-hidden">
        <div className="h-full flex flex-col">
          {activeTab === "statements" && (
            <StatementsTab
              statements={statements}
              loading={statementsLoading}
              filters={statementsFilters}
              onFiltersChange={setStatementsFilters}
              onRefresh={fetchStatements}
              onUploadClick={() => setUploadModalOpen(true)}
              orgSlug={orgSlug}
            />
          )}

          {activeTab === "reconciliation" && (
            <ReconciliationTab
              sessions={sessions}
              loading={sessionsLoading}
              filters={sessionsFilters}
              onFiltersChange={setSessionsFilters}
              onRefresh={fetchSessions}
              selectedSession={selectedSession}
              setSelectedSession={setSelectedSession}
              matches={matches}
              exceptions={exceptions}
              matchesLoading={matchesLoading}
              matchesFilters={matchesFilters}
              onMatchesFiltersChange={setMatchesFilters}
              onRunReconciliation={handleRunReconciliation}
              onConfirmMatch={handleConfirmMatch}
              onRejectMatch={handleRejectMatch}
              fetchMatches={fetchMatches}
              orgSlug={orgSlug}
            />
          )}

          {activeTab === "transactions" && (
            <TransactionsTab
              transactions={transactions}
              loading={transactionsLoading}
              filters={transactionsFilters}
              onFiltersChange={setTransactionsFilters}
              onRefresh={fetchTransactions}
              orgSlug={orgSlug}
            />
          )}
        </div>
      </div>

      <Modal
        isOpen={uploadModalOpen}
        onClose={() => setUploadModalOpen(false)}
        title="Upload Bank Statement"
        size="md"
      >
        <div className="space-y-4">
          <Select
            value={selectedAccountId}
            onChange={(v) => setSelectedAccountId(v)}
            options={accounts.map((account) => ({
              value: account.id,
              label: `${account.name} · ${account.currency}`,
            }))}
            placeholder="Select Financial Account"
            className="w-full"
          />
          {accounts.length === 0 && (
            <p className="text-sm text-[var(--color-text-secondary)]">
              No active accounts are available.{" "}
              <Link
                className="text-[var(--color-action)] underline"
                to={`/t/${orgSlug}/payments/accounts/new`}
              >
                Add a financial account
              </Link>{" "}
              first.
            </p>
          )}
          <Dropzone
            onFilesSelected={handleFileUpload}
            accept=".csv"
            maxFiles={1}
            multiple={false}
          />
          <div className="flex justify-end gap-2 pt-4">
            <Button variant="outline" onClick={() => setUploadModalOpen(false)}>
              Cancel
            </Button>
          </div>
        </div>
      </Modal>

      <Modal
        isOpen={sessionModalOpen}
        onClose={() => setSessionModalOpen(false)}
        title="New reconciliation session"
        size="md"
      >
        <div className="space-y-4">
          <Select
            value={selectedAccountId}
            onChange={setSelectedAccountId}
            options={accounts.map((account) => ({
              value: account.id,
              label: `${account.name} · ${account.currency}`,
            }))}
            placeholder="Select financial account"
            className="w-full"
          />
          <label className="block text-sm">
            Statement period starts
            <input
              type="date"
              value={periodStart}
              onChange={(event) => setPeriodStart(event.target.value)}
              className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
            />
          </label>
          <label className="block text-sm">
            Statement period ends
            <input
              type="date"
              value={periodEnd}
              onChange={(event) => setPeriodEnd(event.target.value)}
              className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
            />
          </label>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setSessionModalOpen(false)}>
              Cancel
            </Button>
            <Button
              onClick={handleCreateSession}
              disabled={
                !selectedAccountId ||
                !periodStart ||
                !periodEnd ||
                capabilitiesLoading ||
                !capabilities.has("reconciliation.run")
              }
            >
              Create session
            </Button>
          </div>
        </div>
      </Modal>

      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={`fixed bottom-4 right-4 z-50 animate-in slide-in-from-right duration-200 flex items-start gap-3 p-4 rounded-[var(--radius-md)] border shadow-lg shadow-black/5 ${
            toast.type === "success"
              ? "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)] border-[var(--color-verified-surface)]"
              : "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)] border-[var(--color-blocking-surface)]"
          }`}
        >
          <div className="flex items-center gap-3">
            <div className="flex-shrink-0 mt-0.5">
              <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
                {toast.type === "success" && (
                  <path
                    d="M22 11.08V12a10 10 0 1 1-5.93-9.14"
                    strokeWidth="2"
                    fill="none"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                )}
                {toast.type === "error" && (
                  <circle cx="12" cy="12" r="10" strokeWidth="2" fill="none" />
                )}
              </svg>
            </div>
            <p className="text-sm">{toast.message}</p>
          </div>
        </div>
      ))}
    </div>
  );
}

function StatementsTab({
  statements,
  loading,
  filters,
  onFiltersChange,
  onRefresh,
  onUploadClick,
  orgSlug,
}: {
  statements: PaginatedResponse<BankStatement> | null;
  loading: boolean;
  filters: { import_status: string; search: string; page: number; page_size: number };
  onFiltersChange: (f: typeof filters) => void;
  onRefresh: () => void;
  onUploadClick: () => void;
  orgSlug: string | undefined;
}) {
  if (!orgSlug) return <LoadingState label="Loading..." />;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <Select
            value={filters.import_status}
            onChange={(v) => onFiltersChange({ ...filters, import_status: v, page: 1 })}
            options={importStatusOptions}
            placeholder="Import Status"
            className="w-40"
          />
        </div>
        <div className="flex items-center gap-3 ml-auto">
          <Button variant="outline" onClick={onRefresh} disabled={loading}>
            <svg
              className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`}
              xmlns="http://www.w3.org/2000/svg"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M21 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
              <path d="M21 12a9 9 0 1 1-9 9 9.75 9.75 0 0 1 6.74-2.74L21 16" />
            </svg>
            Refresh
          </Button>
          <Button onClick={onUploadClick} disabled={loading}>
            <svg
              className="w-4 h-4 mr-2"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="17 8 12 3 7 8" />
              <line x1="12" y1="3" x2="12" y2="15" />
            </svg>
            Upload
          </Button>
        </div>
      </div>

      <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)] overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="bg-[var(--color-surface-subtle)]">
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Statement #
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Account
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Period
              </th>
              <th className="px-4 py-3 text-right text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Balances
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                CCY
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Source
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Import Status
              </th>
              <th className="px-4 py-3 text-right text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Txns
              </th>
              <th className="px-4 py-3 text-right text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--color-border)]">
            {statements?.records.map((row) => (
              <tr key={row.id} className="hover:bg-[var(--color-surface-subtle)] transition-colors">
                <td className="px-4 py-4">
                  {row.statement_number ? (
                    <Link
                      to={`/t/${orgSlug}/payments/bank-statements/${row.id}`}
                      className="font-mono font-medium text-[var(--color-text)] hover:text-[var(--color-focus)]"
                    >
                      {row.statement_number}
                    </Link>
                  ) : (
                    <span className="text-[var(--color-text-muted)]">Auto-generated</span>
                  )}
                </td>
                <td className="px-4 py-4 text-[var(--color-text-secondary)]">
                  {row.financial_account_name ?? `Account ${row.financial_account_id.slice(0, 8)}`}
                </td>
                <td className="px-4 py-4 text-sm">
                  <div>
                    {formatDate(row.statement_period_start)} –{" "}
                    {formatDate(row.statement_period_end)}
                  </div>
                </td>
                <td className="px-4 py-4 text-right text-sm">
                  <div className="text-[var(--color-text-muted)]">
                    Open: {formatCurrency(row.opening_balance, row.currency)}
                  </div>
                  <div className="font-medium text-[var(--color-text)]">
                    Close: {formatCurrency(row.closing_balance, row.currency)}
                  </div>
                </td>
                <td className="px-4 py-4 font-medium text-[var(--color-text-secondary)]">
                  {row.currency}
                </td>
                <td className="px-4 py-4">
                  <span className="px-2 py-0.5 text-xs rounded-full bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]">
                    {row.import_source.toUpperCase()}
                  </span>
                </td>
                <td className="px-4 py-4">
                  <span
                    className={`px-2 py-0.5 text-xs rounded-full ${importStatusColors[row.import_status] || "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]"}`}
                  >
                    {row.import_status.replace("_", " ")}
                  </span>
                </td>
                <td className="px-4 py-4 text-right text-[var(--color-text-secondary)]">
                  {row.transaction_count}
                </td>
                <td className="px-4 py-4">
                  <div className="flex items-center justify-end gap-1">
                    <Link
                      to={`/t/${orgSlug}/payments/bank-statements/${row.id}`}
                      className="p-1.5 text-[var(--color-text-muted)] hover:text-[var(--color-text)]"
                      title="View"
                    >
                      <svg
                        className="w-4 h-4"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      >
                        <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8" />
                        <circle cx="12" cy="12" r="3" />
                      </svg>
                    </Link>
                  </div>
                </td>
              </tr>
            ))}
            {!statements?.records.length && (
              <tr>
                <td colSpan={9} className="px-4 py-12 text-center text-[var(--color-text-muted)]">
                  No bank statements yet. Upload your first statement.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="p-4 border-t border-[var(--color-border)] bg-[var(--color-surface-subtle)] flex items-center justify-between">
        <span className="text-sm text-[var(--color-text-secondary)]">
          Page {statements?.page || 1} of {Math.ceil((statements?.total || 0) / filters.page_size)}
        </span>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => onFiltersChange({ ...filters, page: filters.page - 1 })}
            disabled={filters.page <= 1}
          >
            Previous
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => onFiltersChange({ ...filters, page: filters.page + 1 })}
            disabled={filters.page >= Math.ceil((statements?.total || 0) / filters.page_size)}
          >
            Next
          </Button>
        </div>
      </div>
    </div>
  );
}

function ReconciliationTab({
  sessions,
  loading,
  filters,
  onFiltersChange,
  onRefresh,
  selectedSession,
  setSelectedSession,
  matches,
  exceptions,
  matchesLoading,
  matchesFilters,
  onMatchesFiltersChange,
  onRunReconciliation,
  onConfirmMatch,
  onRejectMatch,
  fetchMatches,
  orgSlug,
}: {
  sessions: PaginatedResponse<ReconciliationSession> | null;
  loading: boolean;
  filters: { status: string; page: number; page_size: number };
  onFiltersChange: (f: typeof filters) => void;
  onRefresh: () => void;
  selectedSession: ReconciliationSession | null;
  setSelectedSession: (s: ReconciliationSession | null) => void;
  matches: ReconciliationMatch[];
  exceptions: ReconciliationException[];
  matchesLoading: boolean;
  matchesFilters: { status: string; page: number; page_size: number };
  onMatchesFiltersChange: (f: typeof matchesFilters) => void;
  onRunReconciliation: (sessionId: string) => void;
  onConfirmMatch: (matchId: string) => void;
  onRejectMatch: (matchId: string) => void;
  fetchMatches: () => void;
  orgSlug: string | undefined;
}) {
  if (!orgSlug)
    return <div className="p-8 text-center text-[var(--color-text-muted)]">Loading...</div>;

  return (
    <div className="space-y-4">
      <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)]">
        <div className="px-5 py-4 border-b border-[var(--color-border)] flex flex-wrap items-center justify-between gap-4">
          <h2 className="text-lg font-semibold text-[var(--color-text)]">
            Reconciliation Sessions
          </h2>
          <div className="flex items-center gap-3">
            <Select
              value={filters.status}
              onChange={(v) => onFiltersChange({ ...filters, status: v, page: 1 })}
              options={sessionStatusOptions}
              placeholder="Status"
              className="w-40"
            />
            <Button variant="outline" onClick={onRefresh} disabled={loading}>
              <svg
                className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`}
                xmlns="http://www.w3.org/2000/svg"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M21 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
                <path d="M21 12a9 9 0 1 1-9 9 9.75 9.75 0 0 1 6.74-2.74L21 16" />
              </svg>
              Refresh
            </Button>
          </div>
        </div>
        <div className="divide-y divide-[var(--color-border)]">
          {sessions?.records.map((session) => (
            <div
              key={session.id}
              className={`px-5 py-4 flex items-center justify-between transition-colors ${
                selectedSession?.id === session.id
                  ? "bg-[var(--color-focus)]/5 border-l-4 border-[var(--color-focus)]"
                  : "hover:bg-[var(--color-surface-subtle)]"
              }`}
              onClick={() =>
                setSelectedSession(selectedSession?.id === session.id ? null : session)
              }
            >
              <div className="flex items-center gap-4 flex-1 min-w-0">
                <div className="w-10 h-10 rounded-[var(--radius-md)] bg-[var(--color-focus)]/10 flex items-center justify-center flex-shrink-0">
                  <svg
                    className="w-5 h-5 text-[var(--color-focus)]"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <rect x="3" y="3" width="18" height="18" rx="2" ry="2" />
                    <path d="M9 3v18" />
                  </svg>
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-3">
                    <p className="font-medium text-[var(--color-text)] truncate">
                      Session {session.id.slice(0, 8)}
                    </p>
                    <span
                      className={`px-2 py-0.5 text-xs rounded-full ${
                        session.status === "completed"
                          ? "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]"
                          : session.status === "running"
                            ? "bg-[var(--color-focus)]/10 text-[var(--color-focus)]"
                            : session.status === "failed"
                              ? "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]"
                              : "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]"
                      }`}
                    >
                      {session.status}
                    </span>
                  </div>
                  <p className="text-sm text-[var(--color-text-secondary)] truncate">
                    {formatDate(session.statement_period_start)} –{" "}
                    {formatDate(session.statement_period_end)}• {session.financial_account_name}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-4 text-sm text-[var(--color-text-secondary)]">
                <span>{session.matched_count} matched</span>
                <span>{session.partial_count} partial</span>
                <span>{session.unmatched_count} unmatched</span>
                <span className="text-[var(--color-blocking-text)]">
                  {session.exception_count} exceptions
                </span>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={(e) => {
                    e.stopPropagation();
                    onRunReconciliation(session.id);
                  }}
                >
                  <svg
                    className="w-4 h-4 mr-1"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <polygon points="5 3 19 12 5 21 5 3" />
                  </svg>
                  Run
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={(e) => {
                    e.stopPropagation();
                    setSelectedSession(selectedSession?.id === session.id ? null : session);
                  }}
                >
                  <svg
                    className="w-4 h-4 mr-1"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8" />
                    <circle cx="12" cy="12" r="3" />
                  </svg>
                  View
                </Button>
              </div>
            </div>
          ))}
          {!sessions?.records.length && (
            <div className="px-5 py-12 text-center text-[var(--color-text-muted)]">
              No reconciliation sessions. Create a session from a bank statement.
            </div>
          )}
        </div>
      </div>

      {selectedSession && (
        <div className="mt-6 bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)]">
          <div className="px-5 py-4 border-b border-[var(--color-border)] flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <h2 className="text-lg font-semibold text-[var(--color-text)]">
                Matches for Session {selectedSession.id.slice(0, 8)}
              </h2>
              <span className="px-2 py-0.5 text-xs rounded-full bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]">
                {selectedSession.total_transactions} transactions
              </span>
            </div>
            <div className="flex items-center gap-3">
              <Select
                value={matchesFilters.status}
                onChange={(v) => onMatchesFiltersChange({ ...matchesFilters, status: v, page: 1 })}
                options={matchStatusOptions}
                placeholder="Match Status"
                className="w-40"
              />
              <Button onClick={fetchMatches} disabled={matchesLoading}>
                <svg
                  className={`w-4 h-4 mr-2 ${matchesLoading ? "animate-spin" : ""}`}
                  xmlns="http://www.w3.org/2000/svg"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M21 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
                  <path d="M21 12a9 9 0 1 1-9 9 9.75 9.75 0 0 1 6.74-2.74L21 16" />
                </svg>
                Refresh
              </Button>
            </div>
          </div>

          <table className="w-full">
            <thead>
              <tr className="bg-[var(--color-surface-subtle)]">
                <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                  Bank Transaction
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                  Match Type
                </th>
                <th className="px-4 py-3 text-right text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                  Confidence
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                  Matched To
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                  Status
                </th>
                <th className="px-4 py-3 text-right text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--color-border)]">
              {matches.map((row) => {
                return (
                  <tr
                    key={row.id}
                    className="hover:bg-[var(--color-surface-subtle)] transition-colors"
                  >
                    <td className="px-5 py-4">
                      <div className="text-sm">
                        <div className="font-medium text-[var(--color-text)] truncate max-w-xs">
                          Bank transaction
                        </div>
                        <div className="text-[var(--color-text-secondary)]">
                          Transaction ID {row.bank_transaction_id.slice(0, 8)}
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      <span className="px-2 py-0.5 text-xs rounded-full bg-[var(--color-surface-subtle)] text-[var(--color-text-secondary)]">
                        {row.match_type.replace("_", " ")}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <div className="text-right">
                        <div className="font-mono font-medium text-[var(--color-text)]">
                          {(parseFloat(row.confidence) * 100).toFixed(1)}%
                        </div>
                        <div className="text-xs text-[var(--color-text-muted)]">
                          PayMatch result
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      {row.payment_record_id ? (
                        <Link
                          to={`/t/${orgSlug}/payments/records/${row.payment_record_id}`}
                          className="text-[var(--color-focus)] hover:underline"
                        >
                          Payment {row.payment_record_id?.slice(0, 8)}
                        </Link>
                      ) : row.payment_obligation_id ? (
                        <Link
                          to={`/t/${orgSlug}/payments/obligations/${row.payment_obligation_id}`}
                          className="text-[var(--color-focus)] hover:underline"
                        >
                          Obligation {row.payment_obligation_id?.slice(0, 8)}
                        </Link>
                      ) : (
                        <span className="text-[var(--color-text-muted)]">Unmatched</span>
                      )}
                    </td>
                    <td className="px-5 py-4">
                      <span
                        className={`px-2 py-0.5 text-xs rounded-full ${matchStatusColors[row.status] || "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]"}`}
                      >
                        {row.status.replace("_", " ")}
                      </span>
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex items-center justify-end gap-1">
                        {row.status === "suggested" || row.status === "manual_review" ? (
                          <>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => onConfirmMatch(row.id)}
                              className="text-[var(--color-verified-text)] hover:bg-[var(--color-verified-surface)]/10"
                              title="Confirm"
                            >
                              <svg
                                className="w-4 h-4 mr-1"
                                fill="none"
                                stroke="currentColor"
                                viewBox="0 0 24 24"
                                strokeWidth="2"
                                strokeLinecap="round"
                                strokeLinejoin="round"
                              >
                                <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
                                <polyline points="22 4 12 14.01 9 11.01" />
                              </svg>
                              Confirm
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => onRejectMatch(row.id)}
                              className="text-[var(--color-blocking-text)] hover:bg-[var(--color-blocking-surface)]/10"
                              title="Reject"
                            >
                              <svg
                                className="w-4 h-4"
                                fill="none"
                                stroke="currentColor"
                                viewBox="0 0 24 24"
                                strokeWidth="2"
                                strokeLinecap="round"
                                strokeLinejoin="round"
                              >
                                <circle cx="12" cy="12" r="10" />
                                <line x1="15" y1="9" x2="9" y2="15" />
                                <line x1="9" y1="9" x2="15" y2="15" />
                              </svg>
                            </Button>
                          </>
                        ) : row.status === "exception" ? (
                          <Link
                            to={`/t/${orgSlug}/payments/investigation?transaction=${row.bank_transaction_id}`}
                            className="text-sm text-[var(--color-focus)] hover:underline"
                          >
                            Investigate
                          </Link>
                        ) : (
                          <span className="text-[var(--color-text-muted)] text-xs">
                            {row.status}
                          </span>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {selectedSession && exceptions.length > 0 && (
        <section className="mt-6 rounded-[var(--radius-md)] border border-[var(--color-warning-text)]/30 bg-[var(--color-surface)]">
          <h2 className="border-b border-[var(--color-border)] p-4 text-lg font-semibold">
            Open exceptions ({exceptions.length})
          </h2>
          <div className="divide-y divide-[var(--color-border)]">
            {exceptions.map((item) => (
              <article key={item.id} className="p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-[var(--color-warning-surface)] px-2 py-1 text-xs font-semibold text-[var(--color-warning-text)]">
                    {item.exception_type.replaceAll("_", " ")}
                  </span>
                  <code className="text-xs">
                    Transaction {item.bank_transaction_id.slice(0, 8)}
                  </code>
                  <time className="ml-auto text-xs text-[var(--color-text-secondary)]">
                    {formatDate(item.created_at)}
                  </time>
                </div>
                <p className="mt-2 text-sm">{item.exception_reason}</p>
                {item.suggested_resolution && (
                  <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                    Suggested: {item.suggested_resolution}
                  </p>
                )}
              </article>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

function TransactionsTab({
  transactions,
  loading,
  filters,
  onFiltersChange,
  onRefresh,
  orgSlug,
}: {
  transactions: PaginatedResponse<BankTransaction> | null;
  loading: boolean;
  filters: { is_reconciled: string; category_id: string; page: number; page_size: number };
  onFiltersChange: (f: typeof filters) => void;
  onRefresh: () => void;
  orgSlug: string | undefined;
}) {
  if (!orgSlug) return <LoadingState label="Loading..." />;

  const directionColors = {
    debit: "text-[var(--color-blocking-text)]",
    credit: "text-[var(--color-verified-text)]",
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <input
            type="text"
            placeholder="Search transactions..."
            value={filters.is_reconciled}
            onChange={(e) => onFiltersChange({ ...filters, is_reconciled: e.target.value })}
            className="w-64 px-3 py-2 border border-[var(--color-border)] rounded-[var(--radius-md)] bg-[var(--color-surface)] text-[var(--color-text)] placeholder-[var(--color-text-muted)] focus:outline-none focus:ring-2 focus:ring-[var(--color-focus)] focus:border-transparent"
          />
          <Select
            value={filters.is_reconciled}
            onChange={(v) => onFiltersChange({ ...filters, is_reconciled: v, page: 1 })}
            options={[
              { value: "", label: "All" },
              { value: "true", label: "Reconciled" },
              { value: "false", label: "Unreconciled" },
              { value: "uncategorized", label: "Uncategorized" },
            ]}
            placeholder="Reconciled"
            className="w-40"
          />
        </div>
        <Button variant="outline" onClick={onRefresh} disabled={loading}>
          <svg
            className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`}
            xmlns="http://www.w3.org/2000/svg"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M21 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
            <path d="M21 12a9 9 0 1 1-9 9 9.75 9.75 0 0 1 6.74-2.74L21 16" />
          </svg>
          Refresh
        </Button>
      </div>

      <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)] overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="bg-[var(--color-surface-subtle)]">
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Description
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Counterparty
              </th>
              <th className="px-4 py-3 text-right text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Amount
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                CCY
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Direction
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Date
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Category
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Reconciled
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                Matched To
              </th>
              <th className="px-4 py-3 text-right text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--color-border)]">
            {transactions?.records.map((row) => (
              <tr key={row.id} className="hover:bg-[var(--color-surface-subtle)] transition-colors">
                <td className="px-4 py-4">
                  <div className="text-sm">
                    <div className="font-medium text-[var(--color-text)] truncate max-w-xs">
                      {row.description}
                    </div>
                    {row.reference && (
                      <div className="text-xs text-[var(--color-text-muted)] font-mono">
                        Ref: {row.reference}
                      </div>
                    )}
                  </div>
                </td>
                <td className="px-4 py-4">
                  {row.counterparty_name ? (
                    <span className="text-[var(--color-text-secondary)]">
                      {row.counterparty_name}
                    </span>
                  ) : (
                    <span className="text-[var(--color-text-muted)]">—</span>
                  )}
                </td>
                <td className="px-4 py-4">
                  <span className={`font-mono ${directionColors[row.direction]}`}>
                    {row.direction === "debit" ? "-" : "+"}
                    {formatCurrency(row.amount, row.currency)}
                  </span>
                </td>
                <td className="px-4 py-4">
                  <span className="font-medium text-[var(--color-text-secondary)]">
                    {row.currency}
                  </span>
                </td>
                <td className="px-4 py-4">
                  <span
                    className={`px-2 py-0.5 text-xs rounded-full ${directionColors[row.direction] === "text-[var(--color-blocking-text)]" ? "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]" : "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]"}`}
                  >
                    {row.direction}
                  </span>
                </td>
                <td className="px-4 py-4 text-sm text-[var(--color-text-secondary)]">
                  {formatDate(row.transaction_date)}
                </td>
                <td className="px-4 py-4">
                  {row.category_name ? (
                    <span className="px-2 py-0.5 text-xs rounded-full bg-[var(--color-focus)]/10 text-[var(--color-focus)]">
                      {row.category_name}
                    </span>
                  ) : (
                    <span className="text-[var(--color-text-muted)]">Uncategorized</span>
                  )}
                </td>
                <td className="px-4 py-4">
                  <span
                    className={`px-2 py-0.5 text-xs rounded-full ${row.is_reconciled ? "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]" : "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]"}`}
                  >
                    {row.is_reconciled ? "Yes" : "No"}
                  </span>
                </td>
                <td className="px-4 py-4">
                  {row.matched_payment_record_id ? (
                    <Link
                      to={`/t/${orgSlug}/payments/records/${row.matched_payment_record_id}`}
                      className="text-[var(--color-focus)] hover:underline text-sm"
                    >
                      Payment
                    </Link>
                  ) : row.matched_obligation_id ? (
                    <Link
                      to={`/t/${orgSlug}/payments/obligations/${row.matched_obligation_id}`}
                      className="text-[var(--color-focus)] hover:underline text-sm"
                    >
                      Obligation
                    </Link>
                  ) : (
                    <span className="text-[var(--color-text-muted)]">—</span>
                  )}
                </td>
                <td className="px-4 py-4">
                  <Link
                    to={`/t/${orgSlug}/payments/investigation?transaction=${row.id}`}
                    className="p-1.5 text-[var(--color-text-muted)] hover:text-[var(--color-text)]"
                    title="Investigate"
                  >
                    <svg
                      className="w-4 h-4"
                      fill="none"
                      stroke="currentColor"
                      viewBox="0 0 24 24"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <line x1="5" y1="12" x2="19" y2="12" />
                      <polyline points="12 5 19 12 12 19" />
                    </svg>
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="p-4 border-t border-[var(--color-border)] bg-[var(--color-surface-subtle)] flex items-center justify-between">
        <span className="text-sm text-[var(--color-text-secondary)]">
          Page {transactions?.page || 1} of{" "}
          {Math.ceil((transactions?.total || 0) / filters.page_size)}
        </span>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => onFiltersChange({ ...filters, page: filters.page - 1 })}
            disabled={filters.page <= 1}
          >
            Previous
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => onFiltersChange({ ...filters, page: filters.page + 1 })}
            disabled={filters.page >= Math.ceil((transactions?.total || 0) / filters.page_size)}
          >
            Next
          </Button>
        </div>
      </div>
    </div>
  );
}
