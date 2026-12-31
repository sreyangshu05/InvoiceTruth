import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useParams } from "react-router";

import { EmptyState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { readCsrfToken } from "@/auth";
import { useOrganization } from "@/contexts/useOrganization";
import { useAuth } from "@/contexts/useAuth";

type Member = {
  membership_id: string;
  user_id: string;
  email: string;
  role: string;
  role_id: string | null;
  status: "active" | "suspended" | "revoked" | "pending";
};

type RoleChoice = { id: string; name: string; description: string | null };
type CreatedInvitation = { acceptance_url: string; expires_at: string };
type Invitation = {
  id: string;
  invited_email: string;
  role: string;
  expires_at: string;
  created_at: string;
  consumed_at: string | null;
  revoked_at: string | null;
};

const PERMISSION_GROUP_MAP: Record<string, string> = {
  document: "Documents & Scanning",
  extraction: "Documents & Scanning",
  procurement: "Purchasing & Delivery",
  delivery: "Purchasing & Delivery",
  partner: "Purchasing & Delivery",
  payment: "Payments & Reconciliation",
  payments: "Payments & Reconciliation",
  financial: "Payments & Reconciliation",
  allocation: "Payments & Reconciliation",
  reconciliation: "Payments & Reconciliation",
  discrepancy: "Discrepancies",
  approval: "Approvals & Workflows",
  workflow: "Approvals & Workflows",
  policy: "Approvals & Workflows",
  evidence: "Evidence & Compliance",
  audit: "Evidence & Compliance",
  retention: "Evidence & Compliance",
  legal_hold: "Evidence & Compliance",
  analytics: "Reports & Analytics",
  report: "Reports & Analytics",
  export: "Reports & Analytics",
  integration: "Integrations",
  membership: "Team & Organization",
  organization: "Team & Organization",
  role: "Team & Organization",
  identity: "Team & Organization",
  tenant: "Team & Organization",
};

const VERB_LABELS: Record<string, string> = {
  read: "View",
  view: "View",
  manage: "Manage",
  configure: "Set up",
  upload: "Upload",
  ocr: "Run text scan (OCR) on",
  correct: "Edit scanned",
  capture: "Record",
  execute: "Run",
  run: "Run",
  decide: "Approve or reject",
  delegate: "Delegate",
  request: "Request",
  invite: "Invite",
  accept_invitation: "Accept invitations for",
  assign: "Assign",
  adjust: "Adjust",
  create: "Create",
  export: "Export",
  schedule: "Schedule",
  query: "Ask questions about",
  register: "Register",
  verify: "Verify",
  investigate: "Investigate",
  resolve: "Resolve",
  waive: "Waive",
  assess: "Assess",
  calibrate: "Tune",
  detect: "Run checks for",
  offboard: "Close",
  manage_own: "Manage own",
  read_sensitive: "View sensitive",
};

const SPECIFIC_PERMISSION_LABELS: Record<string, string> = {
  "document.ocr": "Scan text from documents (OCR)",
  "extraction.correct": "Fix extracted document details",
  "identity.manage_own": "Manage own profile & settings",
  "payment.read_sensitive": "View sensitive payment details",
  "payments.dashboard.view": "View payments dashboard",
  "analytics.sensitive_data.view": "View sensitive analytics data",
  "tenant.offboard": "Close organization account",
  "membership.accept_invitation": "Accept team invitations",
  "legal_hold.read": "View legal holds",
  "legal_hold.manage": "Manage legal holds",
};

function getPermissionGroup(permission: string): string {
  const prefix = permission.split(".")[0] ?? "";
  return PERMISSION_GROUP_MAP[prefix] ?? "Other";
}

function getPermissionLabel(permission: string): string {
  if (SPECIFIC_PERMISSION_LABELS[permission]) {
    return SPECIFIC_PERMISSION_LABELS[permission];
  }
  const parts = permission.split(".");
  if (parts.length < 2) return permission.replaceAll("_", " ");
  const action = parts[parts.length - 1];
  const target = parts
    .slice(0, -1)
    .map((part) => part.replaceAll("_", " "))
    .join(" ");
  const verb = VERB_LABELS[action] ?? action.replaceAll("_", " ");
  const label = `${verb} ${target}`.trim();
  return label.charAt(0).toUpperCase() + label.slice(1);
}

export function TeamMembersPage() {
  const { orgSlug } = useParams<{ orgSlug: string }>();
  const { activeOrganization } = useOrganization();
  const { user } = useAuth();
  const [members, setMembers] = useState<Member[]>([]);
  const [roles, setRoles] = useState<RoleChoice[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [availablePermissions, setAvailablePermissions] = useState<string[]>([]);
  const [roleName, setRoleName] = useState("");
  const [roleDescription, setRoleDescription] = useState("");
  const [selectedPermissions, setSelectedPermissions] = useState<string[]>([]);
  const [permissionSearch, setPermissionSearch] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRoleId, setInviteRoleId] = useState("");
  const [createdInvitation, setCreatedInvitation] = useState<CreatedInvitation | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadMembers = useCallback(async () => {
    if (!orgSlug || !activeOrganization) return;
    setError(null);
    try {
      const response = await fetch(`/api/v1/organizations/${activeOrganization.id}/members`, {
        credentials: "include",
      });
      if (!response.ok) throw new Error("You do not have permission to view this team.");
      const data = (await response.json()) as { items: Member[] };
      setMembers(data.items);
      const rolesResponse = await fetch(
        `/api/v1/organizations/${activeOrganization.id}/assignable-roles`,
        { credentials: "include" },
      );
      if (rolesResponse.ok) {
        const roleData = (await rolesResponse.json()) as {
          items: RoleChoice[];
          available_permissions: string[];
        };
        setRoles(roleData.items);
        setAvailablePermissions(roleData.available_permissions);
        setInviteRoleId((current) => current || roleData.items[0]?.id || "");
      } else {
        setRoles([]);
        setAvailablePermissions([]);
      }
      const invitationsResponse = await fetch(
        `/api/v1/organizations/${activeOrganization.id}/invitations`,
        { credentials: "include" },
      );
      if (invitationsResponse.ok) {
        const invitationData = (await invitationsResponse.json()) as { items: Invitation[] };
        setInvitations(invitationData.items);
      } else {
        setInvitations([]);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Team members are unavailable.");
    } finally {
      setLoading(false);
    }
  }, [activeOrganization, orgSlug]);

  useEffect(() => {
    void loadMembers();
  }, [loadMembers]);

  const updateStatus = async (member: Member, status: "active" | "suspended" | "revoked") => {
    if (!activeOrganization) return;
    const csrf = readCsrfToken();
    if (!csrf) {
      setError("Your session could not be verified. Reload and try again.");
      return;
    }
    setBusyId(member.membership_id);
    setError(null);
    try {
      const response = await fetch(
        `/api/v1/organizations/${activeOrganization.id}/members/${member.membership_id}`,
        {
          method: "PATCH",
          credentials: "include",
          headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
          body: JSON.stringify({ status }),
        },
      );
      if (!response.ok) throw new Error("The membership change was rejected.");
      await loadMembers();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The membership could not be updated.");
    } finally {
      setBusyId(null);
    }
  };

  const revokeInvitation = async (invitation: Invitation) => {
    if (!activeOrganization) return;
    const csrf = readCsrfToken();
    if (!csrf) {
      setError("Your session could not be verified. Reload and try again.");
      return;
    }
    setBusyId(invitation.id);
    setError(null);
    try {
      const response = await fetch(
        `/api/v1/organizations/${activeOrganization.id}/invitations/${invitation.id}`,
        { method: "DELETE", credentials: "include", headers: { "X-CSRF-Token": csrf } },
      );
      if (!response.ok) throw new Error("The invitation could not be revoked.");
      setNotice(`Invitation for ${invitation.invited_email} revoked.`);
      await loadMembers();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The invitation could not be revoked.");
    } finally {
      setBusyId(null);
    }
  };

  const updateRole = async (member: Member, roleId: string) => {
    if (!activeOrganization || !roleId || roleId === member.role_id) return;
    const csrf = readCsrfToken();
    if (!csrf) {
      setError("Your session could not be verified. Reload and try again.");
      return;
    }
    setBusyId(member.membership_id);
    setError(null);
    try {
      const response = await fetch(
        `/api/v1/organizations/${activeOrganization.id}/members/${member.membership_id}`,
        {
          method: "PATCH",
          credentials: "include",
          headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
          body: JSON.stringify({ role_id: roleId }),
        },
      );
      if (!response.ok) throw new Error("The role change was rejected.");
      await loadMembers();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The role could not be updated.");
    } finally {
      setBusyId(null);
    }
  };

  const transferOwnership = async (member: Member) => {
    if (!activeOrganization || member.status !== "active" || member.role === "owner") return;
    const confirmed = window.confirm(
      `Transfer ownership of ${activeOrganization.name} to ${member.email}? ` +
        "They will receive the limited Owner role. You will become a basic Member, " +
        "and both organization sessions will be signed out.",
    );
    if (!confirmed) return;
    const csrf = readCsrfToken();
    if (!csrf) {
      setError("Your session could not be verified. Reload and try again.");
      return;
    }
    setBusyId(member.membership_id);
    setError(null);
    setNotice(null);
    try {
      const response = await fetch(
        `/api/v1/organizations/${activeOrganization.id}/ownership-transfer`,
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
          body: JSON.stringify({
            target_membership_id: member.membership_id,
            confirmation: "TRANSFER_OWNERSHIP",
          }),
        },
      );
      if (!response.ok) throw new Error("Ownership transfer was rejected.");
      setNotice("Ownership transferred. Your organization session is ending.");
      window.setTimeout(() => window.location.assign("/"), 700);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Ownership could not be transferred.");
    } finally {
      setBusyId(null);
    }
  };

  const createRole = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!activeOrganization || selectedPermissions.length === 0) return;
    const csrf = readCsrfToken();
    if (!csrf) {
      setError("Your session could not be verified. Reload and try again.");
      return;
    }
    setBusyId("role-create");
    setError(null);
    try {
      const response = await fetch(`/api/v1/organizations/${activeOrganization.id}/roles`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: JSON.stringify({
          name: roleName,
          description: roleDescription || null,
          permissions: selectedPermissions,
        }),
      });
      if (!response.ok) throw new Error("The role could not be created with those permissions.");
      setRoleName("");
      setRoleDescription("");
      setSelectedPermissions([]);
      await loadMembers();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The role could not be created.");
    } finally {
      setBusyId(null);
    }
  };

  const createInvitation = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!activeOrganization || !inviteRoleId) return;
    const csrf = readCsrfToken();
    if (!csrf) {
      setError("Your session could not be verified. Reload and try again.");
      return;
    }
    setBusyId("invitation-create");
    setError(null);
    setNotice(null);
    setCreatedInvitation(null);
    try {
      const response = await fetch(`/api/v1/organizations/${activeOrganization.id}/invitations`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: JSON.stringify({ invited_email: inviteEmail, role_id: inviteRoleId }),
      });
      if (!response.ok)
        throw new Error("The invitation could not be created. Check your access and try again.");
      const invitation = (await response.json()) as CreatedInvitation;
      setCreatedInvitation(invitation);
      setNotice(`Invitation created for ${inviteEmail}. Copy the link and send it to them.`);
      setInviteEmail("");
      await loadMembers();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The invitation could not be created.");
    } finally {
      setBusyId(null);
    }
  };

  const copyInvitation = async () => {
    if (!createdInvitation) return;
    try {
      await navigator.clipboard.writeText(createdInvitation.acceptance_url);
      setNotice("Invitation link copied.");
    } catch {
      setNotice("Copy the invitation link from the field below and send it to the invited person.");
    }
  };

  if (loading)
    return (
      <div className="p-8" role="status">
        Loading team members…
      </div>
    );
  if (!activeOrganization || !orgSlug) {
    return <EmptyState title="Team unavailable" description="Choose an active organization." />;
  }

  return (
    <PageFrame
      breadcrumb={[
        { label: activeOrganization.name, to: `/t/${orgSlug}` },
        { label: "Team & Members" },
      ]}
      title="Team & Members"
      description="Review organization memberships and manage access within this organization."
    >
      {error && (
        <p className="mb-4 text-sm text-[var(--color-blocking-text)]" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="mb-4 text-sm text-[var(--color-text-secondary)]" role="status">
          {notice}
        </p>
      )}
      {roles.length > 0 && (
        <section
          className="mb-6 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
          aria-labelledby="invite-member-heading"
        >
          <div className="mb-4">
            <h2 id="invite-member-heading" className="font-semibold text-[var(--color-text)]">
              Invite a team member
            </h2>
            <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
              Choose an organization role. The invitation link is shown here so you can send it
              using your preferred channel.
            </p>
          </div>
          <form
            onSubmit={(event) => void createInvitation(event)}
            className="flex flex-wrap items-end gap-3"
          >
            <label className="grid min-w-56 flex-1 gap-1 text-sm font-medium">
              Email address
              <input
                type="email"
                autoComplete="email"
                required
                maxLength={254}
                value={inviteEmail}
                onChange={(event) => setInviteEmail(event.target.value)}
                className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 font-normal"
              />
            </label>
            <label className="grid min-w-48 gap-1 text-sm font-medium">
              Organization role
              <select
                required
                value={inviteRoleId}
                onChange={(event) => setInviteRoleId(event.target.value)}
                className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 font-normal"
              >
                {roles.map((role) => (
                  <option key={role.id} value={role.id}>
                    {role.name}
                  </option>
                ))}
              </select>
            </label>
            <button
              type="submit"
              disabled={busyId === "invitation-create" || !inviteRoleId}
              className="rounded-lg bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] disabled:opacity-60"
            >
              {busyId === "invitation-create" ? "Creating…" : "Create invitation"}
            </button>
          </form>
          {createdInvitation && (
            <div className="mt-4 grid gap-2 rounded-lg bg-[var(--color-surface-subtle)] p-3 sm:grid-cols-[1fr_auto] sm:items-end">
              <label className="grid gap-1 text-xs font-medium text-[var(--color-text-secondary)]">
                Invitation link · expires{" "}
                {new Intl.DateTimeFormat(undefined, {
                  dateStyle: "medium",
                  timeStyle: "short",
                }).format(new Date(createdInvitation.expires_at))}
                <input
                  readOnly
                  value={createdInvitation.acceptance_url}
                  onFocus={(event) => event.currentTarget.select()}
                  className="min-w-0 rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-2 text-sm text-[var(--color-text)]"
                />
              </label>
              <button
                type="button"
                onClick={() => void copyInvitation()}
                className="rounded-lg border border-[var(--color-border)] px-3 py-2 text-sm font-medium hover:bg-[var(--color-surface)]"
              >
                Copy link
              </button>
            </div>
          )}
        </section>
      )}
      {roles.length > 0 && (
        <section
          className="mb-6 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
          aria-labelledby="invitations-heading"
        >
          <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 id="invitations-heading" className="font-semibold text-[var(--color-text)]">
                Invitations
              </h2>
              <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                Review open, accepted, and expired invitations for this organization.
              </p>
            </div>
            <span className="text-xs text-[var(--color-text-muted)]">
              Latest {invitations.length} shown
            </span>
          </div>
          {invitations.length === 0 ? (
            <p className="rounded-lg bg-[var(--color-surface-subtle)] p-4 text-sm text-[var(--color-text-secondary)]">
              No invitations have been created yet.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-[var(--color-text-secondary)]">
                  <tr>
                    <th className="py-2 pr-3 font-medium">Email</th>
                    <th className="py-2 pr-3 font-medium">Role</th>
                    <th className="py-2 pr-3 font-medium">Status</th>
                    <th className="py-2 pr-3 font-medium">Expires</th>
                    <th className="py-2 font-medium">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {invitations.map((invitation) => {
                    const expired = new Date(invitation.expires_at).getTime() <= Date.now();
                    const status = invitation.revoked_at
                      ? "Revoked"
                      : invitation.consumed_at
                        ? "Accepted"
                        : expired
                          ? "Expired"
                          : "Pending";
                    return (
                      <tr
                        key={invitation.id}
                        className="border-b border-[var(--color-border)] last:border-0"
                      >
                        <td className="py-3 pr-3">{invitation.invited_email}</td>
                        <td className="py-3 pr-3">{invitation.role}</td>
                        <td className="py-3 pr-3">
                          <span className="rounded-full bg-[var(--color-surface-subtle)] px-2 py-1 text-xs">
                            {status}
                          </span>
                        </td>
                        <td className="py-3 pr-3">
                          {new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(
                            new Date(invitation.expires_at),
                          )}
                        </td>
                        <td className="py-3">
                          {status === "Pending" && (
                            <button
                              type="button"
                              disabled={busyId === invitation.id}
                              onClick={() => void revokeInvitation(invitation)}
                              className="rounded border border-[var(--color-border)] px-2 py-1 text-xs font-medium text-[var(--color-blocking-text)] disabled:opacity-50"
                            >
                              Revoke
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
      {availablePermissions.length > 0 && (() => {
        const query = permissionSearch.trim().toLowerCase();
        const grouped = new Map<string, string[]>();
        for (const permission of availablePermissions) {
          const group = getPermissionGroup(permission);
          const friendly = getPermissionLabel(permission);
          if (
            query &&
            !friendly.toLowerCase().includes(query) &&
            !group.toLowerCase().includes(query) &&
            !permission.toLowerCase().includes(query)
          ) {
            continue;
          }
          const list = grouped.get(group) ?? [];
          list.push(permission);
          grouped.set(group, list);
        }
        const entries = Array.from(grouped.entries()).sort(([a], [b]) => a.localeCompare(b));
        return (
          <form
            onSubmit={(event) => void createRole(event)}
            className="mb-6 space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
          >
            <div>
              <h2 className="text-base font-semibold">Create a custom role</h2>
              <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                Give this role a name and choose what people with it can do. You can only grant
                access that you already have.
              </p>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="grid gap-1 text-sm font-medium">
                Role name
                <input
                  required
                  minLength={2}
                  maxLength={64}
                  pattern="[A-Za-z][A-Za-z0-9_-]+"
                  placeholder="e.g. Accounts_Reviewer"
                  value={roleName}
                  onChange={(event) => setRoleName(event.target.value)}
                  className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 font-normal"
                />
              </label>
              <label className="grid gap-1 text-sm font-medium">
                Short description
                <input
                  maxLength={256}
                  placeholder="What is this role responsible for?"
                  value={roleDescription}
                  onChange={(event) => setRoleDescription(event.target.value)}
                  className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 font-normal"
                />
              </label>
            </div>
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-medium">
                  Choose what this role can do ({selectedPermissions.length} selected)
                </p>
                <div className="flex items-center gap-2">
                  <input
                    type="search"
                    value={permissionSearch}
                    onChange={(event) => setPermissionSearch(event.target.value)}
                    placeholder="Find a permission..."
                    aria-label="Find a permission"
                    className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1.5 text-sm"
                  />
                  {selectedPermissions.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setSelectedPermissions([])}
                      className="text-xs text-[var(--color-text-secondary)] underline hover:text-[var(--color-text)]"
                    >
                      Clear all
                    </button>
                  )}
                </div>
              </div>
              {entries.length === 0 ? (
                <p className="text-sm text-[var(--color-text-secondary)]">
                  No permissions match &ldquo;{permissionSearch}&rdquo;.
                </p>
              ) : (
                <div className="grid gap-3 md:grid-cols-2">
                  {entries.map(([group, permissions]) => {
                    const selectedInGroup = permissions.filter((item) =>
                      selectedPermissions.includes(item),
                    ).length;
                    const allSelected = selectedInGroup === permissions.length;
                    return (
                      <fieldset
                        key={group}
                        className="rounded-[var(--radius-md)] border border-[var(--color-border)] p-3"
                      >
                        <div className="mb-2 flex items-center justify-between gap-2 border-b border-[var(--color-border)] pb-2">
                          <legend className="text-sm font-semibold">{group}</legend>
                          <div className="flex items-center gap-2 text-xs">
                            <span className="text-[var(--color-text-secondary)]">
                              {selectedInGroup}/{permissions.length}
                            </span>
                            <button
                              type="button"
                              onClick={() =>
                                setSelectedPermissions((current) =>
                                  allSelected
                                    ? current.filter((item) => !permissions.includes(item))
                                    : Array.from(new Set([...current, ...permissions])),
                                )
                              }
                              className="font-medium underline hover:opacity-80"
                            >
                              {allSelected ? "Clear" : "Select all"}
                            </button>
                          </div>
                        </div>
                        <div className="grid gap-1.5 sm:grid-cols-2">
                          {permissions.map((permission) => (
                            <label
                              key={permission}
                              className="flex cursor-pointer items-center gap-2 rounded px-1.5 py-1 text-sm hover:bg-[var(--color-surface-muted,rgba(0,0,0,0.03))]"
                            >
                              <input
                                type="checkbox"
                                checked={selectedPermissions.includes(permission)}
                                onChange={(event) =>
                                  setSelectedPermissions((current) =>
                                    event.target.checked
                                      ? [...current, permission]
                                      : current.filter((item) => item !== permission),
                                  )
                                }
                              />
                              <span>{getPermissionLabel(permission)}</span>
                            </label>
                          ))}
                        </div>
                      </fieldset>
                    );
                  })}
                </div>
              )}
            </div>
            <div className="flex items-center justify-end gap-3 pt-1">
              <button
                type="submit"
                disabled={busyId === "role-create" || selectedPermissions.length === 0}
                className="rounded-[var(--radius-md)] bg-[var(--color-accent,#0f6a5c)] px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
              >
                {selectedPermissions.length > 0
                  ? `Create role (${selectedPermissions.length} permissions)`
                  : "Create role"}
              </button>
            </div>
          </form>
        );
      })()}
      {members.length === 0 ? (
        <EmptyState
          title="No members found"
          description="This organization has no visible memberships."
        />
      ) : (
        <div className="overflow-x-auto rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)]">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-[var(--color-border)] text-[var(--color-text-secondary)]">
              <tr>
                <th className="p-3 font-medium">Member</th>
                <th className="p-3 font-medium">Role</th>
                <th className="p-3 font-medium">Status</th>
                <th className="p-3 font-medium">Access</th>
              </tr>
            </thead>
            <tbody>
              {members.map((member) => {
                const protectedMembership = member.role === "owner" || member.user_id === user?.id;
                return (
                  <tr
                    key={member.membership_id}
                    className="border-b border-[var(--color-border)] last:border-0"
                  >
                    <td className="p-3">{member.email}</td>
                    <td className="p-3">
                      <select
                        aria-label={`Role for ${member.email}`}
                        value={member.role_id ?? ""}
                        disabled={
                          protectedMembership ||
                          member.status === "revoked" ||
                          roles.length === 0 ||
                          busyId === member.membership_id
                        }
                        onChange={(event) => void updateRole(member, event.target.value)}
                        className="rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-1 disabled:opacity-60"
                      >
                        {member.role_id && !roles.some((role) => role.id === member.role_id) && (
                          <option value={member.role_id}>{member.role}</option>
                        )}
                        {roles.map((role) => (
                          <option key={role.id} value={role.id}>
                            {role.name}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="p-3">{member.status}</td>
                    <td className="p-3">
                      <div className="flex flex-wrap gap-2">
                        {member.status === "active" && (
                          <button
                            type="button"
                            disabled={protectedMembership || busyId === member.membership_id}
                            onClick={() => void updateStatus(member, "suspended")}
                            className="rounded border border-[var(--color-border)] px-2 py-1 disabled:opacity-50"
                          >
                            Suspend
                          </button>
                        )}
                        {member.status === "suspended" && (
                          <button
                            type="button"
                            disabled={protectedMembership || busyId === member.membership_id}
                            onClick={() => void updateStatus(member, "active")}
                            className="rounded border border-[var(--color-border)] px-2 py-1 disabled:opacity-50"
                          >
                            Restore
                          </button>
                        )}
                        {member.status !== "revoked" && (
                          <button
                            type="button"
                            disabled={protectedMembership || busyId === member.membership_id}
                            onClick={() => void updateStatus(member, "revoked")}
                            className="rounded border border-[var(--color-border)] px-2 py-1 text-[var(--color-blocking-text)] disabled:opacity-50"
                          >
                            Revoke
                          </button>
                        )}
                        {member.role !== "owner" && member.status === "active" && (
                          <button
                            type="button"
                            disabled={
                              member.user_id !== user?.id || busyId === member.membership_id
                            }
                            onClick={() => void transferOwnership(member)}
                            className="rounded border border-[var(--color-border)] px-2 py-1 disabled:opacity-50"
                          >
                            Transfer ownership
                          </button>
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
    </PageFrame>
  );
}
