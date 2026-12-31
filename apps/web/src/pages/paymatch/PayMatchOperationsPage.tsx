import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router";

import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { Button } from "@/components/ui/Button";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { apiClient } from "@/lib/api";
import { formatDate } from "@/lib/format";

type Category = {
  id: string;
  name: string;
  category_type: string;
  description: string | null;
  is_active: boolean;
  is_system: boolean;
  priority: number;
};
type Rule = {
  id: string;
  category_id: string;
  rule_name: string;
  description_contains: string | null;
  counterparty_name_contains: string | null;
  priority: number;
  is_active: boolean;
};
type Payment = {
  id: string;
  payment_number: string;
  amount: string;
  currency: string;
  status: string;
};
type Statement = {
  id: string;
  statement_number: string | null;
  currency: string;
  import_status: string;
  statement_period_start: string;
  statement_period_end: string;
};
type AuditEvent = {
  id: string;
  event_type: string;
  actor_user_id: string | null;
  entity_type: string;
  entity_id: string;
  reason_code: string | null;
  created_at: string;
  previous_values: Record<string, unknown> | null;
  new_values: Record<string, unknown> | null;
};
type Tab = "categories" | "settlement" | "exceptions" | "audit";
const inputClass =
  "mt-1 block w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2";
const cardClass =
  "rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5";
const issue = (cause: unknown, fallback: string) =>
  cause instanceof Error ? cause.message : fallback;

export function PayMatchOperationsPage() {
  const { orgSlug = "" } = useParams();
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const [tab, setTab] = useState<Tab>("categories");
  const [categories, setCategories] = useState<Category[]>([]);
  const [rules, setRules] = useState<Rule[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [statements, setStatements] = useState<Statement[]>([]);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [auditTotal, setAuditTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [categoryForm, setCategoryForm] = useState({
    name: "",
    description: "",
    category_type: "general",
  });
  const [ruleForm, setRuleForm] = useState({
    rule_name: "",
    category_id: "",
    description_contains: "",
    priority: "0",
  });
  const [settlementForm, setSettlementForm] = useState({
    payment_record_id: "",
    settled_amount: "",
    settlement_date: new Date().toISOString().slice(0, 10),
    notes: "",
  });
  const [statementId, setStatementId] = useState("");
  const [feeResult, setFeeResult] = useState<string | null>(null);
  const [adjustmentResult, setAdjustmentResult] = useState<string | null>(null);
  const [adjustment, setAdjustment] = useState({
    kind: "refund",
    payment_record_id: "",
    type: "partial",
    direction: "supplier_refund",
    amount: "",
    currency: "USD",
    reason: "",
    reason_code: "",
    reference_number: "",
    card_network: "",
    chargeback_date: new Date().toISOString().slice(0, 10),
    response_due_date: "",
  });

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [categoryResponse, ruleResponse, paymentResponse, statementResponse, auditResponse] =
        await Promise.all([
          apiClient.get<Category[]>("/payments/categories?include_system=true"),
          apiClient.get<[Rule[], number]>("/payments/categories/rules?page=1&page_size=200"),
          apiClient.get<{ records: Payment[] }>("/payments/records?page=1&page_size=200"),
          apiClient.get<{ statements: Statement[] }>(
            "/payments/bank-statements?page=1&page_size=200",
          ),
          apiClient
            .get<[AuditEvent[], number]>("/payments/audit?page=1&page_size=100")
            .catch(() => ({ data: [[], 0] as [AuditEvent[], number] })),
        ]);
      setCategories(categoryResponse.data);
      setRules(ruleResponse.data[0]);
      setPayments(paymentResponse.data.records);
      setStatements(statementResponse.data.statements);
      setAudit(auditResponse.data[0]);
      setAuditTotal(auditResponse.data[1]);
    } catch (cause) {
      setError(issue(cause, "Could not load PayMatch operations."));
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);

  const createCategory = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await apiClient.post("/payments/categories", {
        ...categoryForm,
        description: categoryForm.description || null,
      });
      setCategoryForm({ name: "", description: "", category_type: "general" });
      await load();
    } catch (cause) {
      setError(issue(cause, "Could not create category."));
    } finally {
      setBusy(false);
    }
  };
  const createRule = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await apiClient.post("/payments/categories/rules", {
        ...ruleForm,
        description_contains: ruleForm.description_contains || null,
        counterparty_name_contains: null,
        priority: Number(ruleForm.priority),
        is_active: true,
      });
      setRuleForm({ rule_name: "", category_id: "", description_contains: "", priority: "0" });
      await load();
    } catch (cause) {
      setError(issue(cause, "Could not create categorization rule."));
    } finally {
      setBusy(false);
    }
  };
  const createSettlement = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await apiClient.post("/payments/settlement/verify", {
        ...settlementForm,
        settlement_date: new Date(`${settlementForm.settlement_date}T12:00:00Z`).toISOString(),
        bank_transaction_id: null,
        evidence_id: null,
        settled_amount: settlementForm.settled_amount,
      });
      setSettlementForm({ ...settlementForm, settled_amount: "", notes: "" });
      await load();
    } catch (cause) {
      setError(issue(cause, "Could not record settlement verification."));
    } finally {
      setBusy(false);
    }
  };
  const detectFees = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setFeeResult(null);
    try {
      const response = await apiClient.post<unknown[]>(
        `/payments/fees/detect?bank_statement_id=${encodeURIComponent(statementId)}`,
      );
      setFeeResult(`${response.data.length} fee transaction(s) detected and categorized.`);
      await load();
    } catch (cause) {
      setError(issue(cause, "Could not detect fees."));
    } finally {
      setBusy(false);
    }
  };
  const createAdjustment = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setAdjustmentResult(null);
    try {
      const endpoint =
        adjustment.kind === "refund"
          ? "/payments/refunds"
          : adjustment.kind === "reversal"
            ? "/payments/reversals"
            : "/payments/chargebacks";
      const payload =
        adjustment.kind === "refund"
          ? {
              original_payment_record_id: adjustment.payment_record_id,
              refund_type: adjustment.type,
              refund_direction: adjustment.direction,
              amount: adjustment.amount,
              currency: adjustment.currency,
              reason: adjustment.reason,
              reason_code: adjustment.reason_code || null,
            }
          : adjustment.kind === "reversal"
            ? {
                original_payment_record_id: adjustment.payment_record_id,
                reversal_type: adjustment.type,
                amount: adjustment.amount,
                currency: adjustment.currency,
                reason: adjustment.reason,
                reason_code: adjustment.reason_code || null,
              }
            : {
                original_payment_record_id: adjustment.payment_record_id,
                chargeback_number: adjustment.reference_number,
                card_network: adjustment.card_network || null,
                reason_code: adjustment.reason_code,
                reason_description: adjustment.reason,
                chargeback_amount: adjustment.amount,
                chargeback_currency: adjustment.currency,
                chargeback_date: new Date(`${adjustment.chargeback_date}T12:00:00Z`).toISOString(),
                response_due_date: new Date(
                  `${adjustment.response_due_date}T12:00:00Z`,
                ).toISOString(),
              };
      const response = await apiClient.post<{
        refund_number?: string;
        reversal_number?: string;
        chargeback_number?: string;
      }>(endpoint, payload);
      setAdjustmentResult(
        `${adjustment.kind} recorded: ${response.data.refund_number ?? response.data.reversal_number ?? response.data.chargeback_number ?? "saved"}.`,
      );
      await load();
    } catch (cause) {
      setError(issue(cause, "Could not record this payment exception."));
    } finally {
      setBusy(false);
    }
  };
  const toggleRule = async (rule: Rule) => {
    setBusy(true);
    setError(null);
    try {
      await apiClient.patch(`/payments/categories/rules/${rule.id}`, {
        is_active: !rule.is_active,
      });
      await load();
    } catch (cause) {
      setError(issue(cause, "Could not update the rule."));
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <LoadingState label="Loading PayMatch operations" />;
  if (error && !categories.length && !payments.length)
    return (
      <ErrorState
        title="PayMatch operations unavailable"
        description={error}
        onRetry={() => void load()}
      />
    );
  return (
    <PageFrame
      breadcrumb={[{ label: "PayMatch", to: `/t/${orgSlug}/payments` }, { label: "Operations" }]}
      title="PayMatch operations"
      description="Configure transaction categorization, verify settlements, detect statement fees, and review financial audit events."
    >
      {error && (
        <p role="alert" className="mb-4 rounded bg-[var(--color-blocking-surface)] p-3 text-sm">
          {error}
        </p>
      )}
      <nav className="mb-5 flex flex-wrap gap-2" aria-label="PayMatch operations tabs">
        {(["categories", "settlement", "exceptions", "audit"] as const).map((item) => (
          <Button
            key={item}
            variant={tab === item ? "primary" : "outline"}
            onClick={() => setTab(item)}
          >
            {item === "categories"
              ? "Categories & rules"
              : item === "settlement"
                ? "Settlement & fees"
                : item === "exceptions"
                  ? "Refunds & exceptions"
                  : "Audit trail"}
          </Button>
        ))}
      </nav>

      {tab === "categories" && (
        <div className="grid gap-5 xl:grid-cols-2">
          <form onSubmit={createCategory} className={`${cardClass} space-y-3`}>
            <div>
              <h2 className="text-lg font-semibold">Create transaction category</h2>
              <p className="text-sm text-[var(--color-text-secondary)]">
                Categories organize imported bank transactions for reconciliation.
              </p>
            </div>
            <label className="block text-sm">
              Name
              <input
                required
                maxLength={128}
                value={categoryForm.name}
                onChange={(event) => setCategoryForm({ ...categoryForm, name: event.target.value })}
                className={inputClass}
              />
            </label>
            <label className="block text-sm">
              Type
              <select
                value={categoryForm.category_type}
                onChange={(event) =>
                  setCategoryForm({ ...categoryForm, category_type: event.target.value })
                }
                className={inputClass}
              >
                {[
                  "general",
                  "payment",
                  "receipt",
                  "fee",
                  "tax",
                  "payroll",
                  "transfer",
                  "interest",
                  "refund",
                  "other",
                ].map((type) => (
                  <option key={type} value={type}>
                    {type}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Description
              <input
                value={categoryForm.description}
                onChange={(event) =>
                  setCategoryForm({ ...categoryForm, description: event.target.value })
                }
                className={inputClass}
              />
            </label>
            <Button
              type="submit"
              disabled={busy || capabilitiesLoading || !capabilities.has("financial.adjust")}
            >
              Create category
            </Button>
          </form>
          <form onSubmit={createRule} className={`${cardClass} space-y-3`}>
            <div>
              <h2 className="text-lg font-semibold">Add auto-categorization rule</h2>
              <p className="text-sm text-[var(--color-text-secondary)]">
                Rules compare transaction descriptions and route matching rows into a category.
              </p>
            </div>
            <label className="block text-sm">
              Rule name
              <input
                required
                maxLength={255}
                value={ruleForm.rule_name}
                onChange={(event) => setRuleForm({ ...ruleForm, rule_name: event.target.value })}
                className={inputClass}
              />
            </label>
            <label className="block text-sm">
              Category
              <select
                required
                value={ruleForm.category_id}
                onChange={(event) => setRuleForm({ ...ruleForm, category_id: event.target.value })}
                className={inputClass}
              >
                <option value="">Choose category</option>
                {categories.map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Description contains
              <input
                value={ruleForm.description_contains}
                onChange={(event) =>
                  setRuleForm({ ...ruleForm, description_contains: event.target.value })
                }
                className={inputClass}
              />
            </label>
            <label className="block text-sm">
              Priority
              <input
                type="number"
                min="0"
                value={ruleForm.priority}
                onChange={(event) => setRuleForm({ ...ruleForm, priority: event.target.value })}
                className={inputClass}
              />
            </label>
            <Button
              type="submit"
              disabled={
                busy ||
                capabilitiesLoading ||
                !capabilities.has("financial.adjust") ||
                categories.length === 0
              }
            >
              Create rule
            </Button>
          </form>
          <section className={`${cardClass} overflow-x-auto xl:col-span-2`}>
            <h2 className="mb-3 text-lg font-semibold">Transaction categories</h2>
            {categories.length ? (
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                  <tr>
                    <th className="py-2">Name</th>
                    <th className="py-2">Type</th>
                    <th className="py-2">Source</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {categories.map((category) => (
                    <tr key={category.id}>
                      <td className="py-3 font-medium">{category.name}</td>
                      <td className="py-3 capitalize">{category.category_type}</td>
                      <td className="py-3">{category.is_system ? "System" : "Organization"}</td>
                      <td className="py-3">{category.is_active ? "Active" : "Inactive"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="text-sm text-[var(--color-text-secondary)]">
                No categories are configured.
              </p>
            )}
          </section>
          <section className={`${cardClass} overflow-x-auto xl:col-span-2`}>
            <h2 className="mb-3 text-lg font-semibold">Categorization rules</h2>
            {rules.length ? (
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                  <tr>
                    <th className="py-2">Rule</th>
                    <th className="py-2">Category</th>
                    <th className="py-2">Description match</th>
                    <th className="py-2">Priority</th>
                    <th className="py-2">Status</th>
                    <th />
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {rules.map((rule) => (
                    <tr key={rule.id}>
                      <td className="py-3 font-medium">{rule.rule_name}</td>
                      <td className="py-3">
                        {categories.find((category) => category.id === rule.category_id)?.name ??
                          "—"}
                      </td>
                      <td className="py-3">
                        {rule.description_contains ?? rule.counterparty_name_contains ?? "—"}
                      </td>
                      <td className="py-3">{rule.priority}</td>
                      <td className="py-3">{rule.is_active ? "Active" : "Paused"}</td>
                      <td className="py-3 text-right">
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={
                            busy || capabilitiesLoading || !capabilities.has("financial.adjust")
                          }
                          onClick={() => void toggleRule(rule)}
                        >
                          {rule.is_active ? "Pause" : "Enable"}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="text-sm text-[var(--color-text-secondary)]">
                No categorization rules yet.
              </p>
            )}
          </section>
        </div>
      )}

      {tab === "settlement" && (
        <div className="grid gap-5 xl:grid-cols-2">
          <form onSubmit={createSettlement} className={`${cardClass} space-y-3`}>
            <div>
              <h2 className="text-lg font-semibold">Verify settlement</h2>
              <p className="text-sm text-[var(--color-text-secondary)]">
                Record a verified amount and date against a payment record.
              </p>
            </div>
            <label className="block text-sm">
              Payment
              <select
                required
                value={settlementForm.payment_record_id}
                onChange={(event) => {
                  const payment = payments.find((item) => item.id === event.target.value);
                  setSettlementForm({
                    ...settlementForm,
                    payment_record_id: event.target.value,
                    settled_amount: payment?.amount ?? "",
                  });
                }}
                className={inputClass}
              >
                <option value="">Choose payment</option>
                {payments.map((payment) => (
                  <option key={payment.id} value={payment.id}>
                    {payment.payment_number} · {payment.currency} {payment.amount} ·{" "}
                    {payment.status}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Settled amount
              <input
                required
                type="number"
                min="0"
                step="0.01"
                value={settlementForm.settled_amount}
                onChange={(event) =>
                  setSettlementForm({ ...settlementForm, settled_amount: event.target.value })
                }
                className={inputClass}
              />
            </label>
            <label className="block text-sm">
              Settlement date
              <input
                required
                type="date"
                value={settlementForm.settlement_date}
                onChange={(event) =>
                  setSettlementForm({ ...settlementForm, settlement_date: event.target.value })
                }
                className={inputClass}
              />
            </label>
            <label className="block text-sm">
              Notes
              <input
                value={settlementForm.notes}
                onChange={(event) =>
                  setSettlementForm({ ...settlementForm, notes: event.target.value })
                }
                className={inputClass}
              />
            </label>
            <Button
              type="submit"
              disabled={busy || capabilitiesLoading || !capabilities.has("reconciliation.decide")}
            >
              Record verification
            </Button>
          </form>
          <form onSubmit={detectFees} className={`${cardClass} space-y-3`}>
            <div>
              <h2 className="text-lg font-semibold">Detect bank fees</h2>
              <p className="text-sm text-[var(--color-text-secondary)]">
                Find and categorize likely fee rows in an imported bank statement.
              </p>
            </div>
            <label className="block text-sm">
              Statement
              <select
                required
                value={statementId}
                onChange={(event) => setStatementId(event.target.value)}
                className={inputClass}
              >
                <option value="">Choose statement</option>
                {statements.map((statement) => (
                  <option key={statement.id} value={statement.id}>
                    {statement.statement_number ?? statement.id.slice(0, 8)} ·{" "}
                    {formatDate(statement.statement_period_start)} –{" "}
                    {formatDate(statement.statement_period_end)} · {statement.import_status}
                  </option>
                ))}
              </select>
            </label>
            <Button
              type="submit"
              disabled={
                busy ||
                capabilitiesLoading ||
                !capabilities.has("financial.adjust") ||
                statements.length === 0
              }
            >
              Detect fees
            </Button>
            {feeResult && (
              <p role="status" className="rounded bg-[var(--color-verified-surface)] p-3 text-sm">
                {feeResult}
              </p>
            )}
          </form>
        </div>
      )}

      {tab === "exceptions" && (
        <form onSubmit={createAdjustment} className={`${cardClass} max-w-3xl space-y-4`}>
          <div>
            <h2 className="text-lg font-semibold">Record a refund, reversal, or chargeback</h2>
            <p className="text-sm text-[var(--color-text-secondary)]">
              Create an auditable exception record against an existing payment.
            </p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm">
              Record type
              <select
                value={adjustment.kind}
                onChange={(event) =>
                  setAdjustment({
                    ...adjustment,
                    kind: event.target.value,
                    type:
                      event.target.value === "refund"
                        ? "partial"
                        : event.target.value === "reversal"
                          ? "error_correction"
                          : "",
                  })
                }
                className={inputClass}
              >
                <option value="refund">Refund</option>
                <option value="reversal">Reversal</option>
                <option value="chargeback">Chargeback</option>
              </select>
            </label>
            <label className="block text-sm">
              Payment
              <select
                required
                value={adjustment.payment_record_id}
                onChange={(event) => {
                  const payment = payments.find((item) => item.id === event.target.value);
                  setAdjustment({
                    ...adjustment,
                    payment_record_id: event.target.value,
                    currency: payment?.currency ?? "USD",
                  });
                }}
                className={inputClass}
              >
                <option value="">Choose payment</option>
                {payments.map((payment) => (
                  <option key={payment.id} value={payment.id}>
                    {payment.payment_number} · {payment.currency} {payment.amount}
                  </option>
                ))}
              </select>
            </label>
            {adjustment.kind !== "chargeback" && (
              <label className="block text-sm">
                {adjustment.kind === "refund" ? "Refund type" : "Reversal type"}
                <select
                  value={adjustment.type}
                  onChange={(event) => setAdjustment({ ...adjustment, type: event.target.value })}
                  className={inputClass}
                >
                  {(adjustment.kind === "refund"
                    ? [
                        "full",
                        "partial",
                        "goodwill",
                        "warranty",
                        "overpayment",
                        "duplicate_payment",
                      ]
                    : [
                        "bank_initiated",
                        "customer_requested",
                        "error_correction",
                        "fraud",
                        "duplicate",
                        "compliance",
                      ]
                  ).map((type) => (
                    <option key={type} value={type}>
                      {type.replaceAll("_", " ")}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {adjustment.kind === "refund" && (
              <label className="block text-sm">
                Direction
                <select
                  value={adjustment.direction}
                  onChange={(event) =>
                    setAdjustment({ ...adjustment, direction: event.target.value })
                  }
                  className={inputClass}
                >
                  <option value="supplier_refund">Supplier refund</option>
                  <option value="customer_refund">Customer refund</option>
                </select>
              </label>
            )}
            <label className="block text-sm">
              Amount
              <input
                required
                type="number"
                min="0.01"
                step="0.01"
                value={adjustment.amount}
                onChange={(event) => setAdjustment({ ...adjustment, amount: event.target.value })}
                className={inputClass}
              />
            </label>
            <label className="block text-sm">
              Currency
              <input
                required
                maxLength={3}
                value={adjustment.currency}
                onChange={(event) =>
                  setAdjustment({ ...adjustment, currency: event.target.value.toUpperCase() })
                }
                className={`${inputClass} uppercase`}
              />
            </label>
            {adjustment.kind === "chargeback" && (
              <>
                <label className="block text-sm">
                  Chargeback number
                  <input
                    required
                    maxLength={64}
                    value={adjustment.reference_number}
                    onChange={(event) =>
                      setAdjustment({ ...adjustment, reference_number: event.target.value })
                    }
                    className={inputClass}
                  />
                </label>
                <label className="block text-sm">
                  Card network
                  <select
                    value={adjustment.card_network}
                    onChange={(event) =>
                      setAdjustment({ ...adjustment, card_network: event.target.value })
                    }
                    className={inputClass}
                  >
                    <option value="">Unspecified</option>
                    {["visa", "mastercard", "amex", "discover", "other"].map((network) => (
                      <option key={network}>{network}</option>
                    ))}
                  </select>
                </label>
                <label className="block text-sm">
                  Chargeback date
                  <input
                    required
                    type="date"
                    value={adjustment.chargeback_date}
                    onChange={(event) =>
                      setAdjustment({ ...adjustment, chargeback_date: event.target.value })
                    }
                    className={inputClass}
                  />
                </label>
                <label className="block text-sm">
                  Response due
                  <input
                    required
                    type="date"
                    value={adjustment.response_due_date}
                    onChange={(event) =>
                      setAdjustment({ ...adjustment, response_due_date: event.target.value })
                    }
                    className={inputClass}
                  />
                </label>
              </>
            )}
            <label className="block text-sm">
              Reason code
              <input
                required={adjustment.kind === "chargeback"}
                value={adjustment.reason_code}
                onChange={(event) =>
                  setAdjustment({ ...adjustment, reason_code: event.target.value })
                }
                className={inputClass}
              />
            </label>
            <label className="block text-sm sm:col-span-2">
              Reason / description
              <textarea
                required
                value={adjustment.reason}
                onChange={(event) => setAdjustment({ ...adjustment, reason: event.target.value })}
                className={inputClass}
                rows={3}
              />
            </label>
          </div>
          <Button
            type="submit"
            disabled={busy || capabilitiesLoading || !capabilities.has("payment.manage")}
          >
            Record {adjustment.kind}
          </Button>
          {adjustmentResult && (
            <p role="status" className="rounded bg-[var(--color-verified-surface)] p-3 text-sm">
              {adjustmentResult}
            </p>
          )}
        </form>
      )}

      {tab === "audit" && (
        <section className={`${cardClass} overflow-x-auto`}>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-lg font-semibold">Payment audit trail</h2>
              <p className="text-sm text-[var(--color-text-secondary)]">
                {auditTotal} events available
              </p>
            </div>
            <Button variant="outline" onClick={() => void load()} disabled={busy}>
              Refresh
            </Button>
          </div>
          {audit.length ? (
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                <tr>
                  <th className="py-2 pr-3">Time</th>
                  <th className="py-2 pr-3">Event</th>
                  <th className="py-2 pr-3">Entity</th>
                  <th className="py-2 pr-3">Actor</th>
                  <th className="py-2">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]">
                {audit.map((event) => (
                  <tr key={event.id}>
                    <td className="py-3 pr-3">{new Date(event.created_at).toLocaleString()}</td>
                    <td className="py-3 pr-3">{event.event_type}</td>
                    <td className="py-3 pr-3">
                      <span className="capitalize">{event.entity_type.replaceAll("_", " ")}</span>
                      <br />
                      <code className="text-xs">{event.entity_id}</code>
                    </td>
                    <td className="py-3 pr-3 font-mono text-xs">
                      {event.actor_user_id ?? "System"}
                    </td>
                    <td className="py-3">{event.reason_code ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="py-8 text-center text-sm text-[var(--color-text-secondary)]">
              No audit events are recorded yet.
            </p>
          )}
          <p className="mt-3 text-xs text-[var(--color-text-secondary)]">
            Audit access requires the audit.read capability.{" "}
            <Link className="underline" to={`/t/${orgSlug}/payments`}>
              Return to PayMatch
            </Link>
          </p>
        </section>
      )}
    </PageFrame>
  );
}
