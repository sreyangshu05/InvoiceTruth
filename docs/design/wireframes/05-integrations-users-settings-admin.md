# Wireframes 05 - Integrations, Users, Settings and Administration

## 22. Integration management

Route: `/t/:tenantSlug/settings/integrations`; conditional on an approved, shipped provider/channel.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Settings / Integrations                              |
|                       | Manual fallback: PDF/CSV and direct upload available |
|                       | Provider | Purpose | Scopes | Status | Last sync      |
|                       | [Connect only enabled provider] [View status]         |
|                       | Consent / permissions / disconnect instructions      |
+-----------------------+--------------------------------------------------------+
```

- **Content hierarchy:** Manual fallback, approved provider connections, scope/status/last successful sync, consent and recovery.
- **Actions:** Connect, validate/test, reauthorize, revoke; no raw secret display.
- **Data table/form:** Connection list; OAuth consent occurs with provider, not a local password form.
- **Modal:** Confirm disconnect/revoke and data implications; consent scope review may be a dedicated step.
- **States:** Disabled provider absent; pending consent; connected; reauth required; transient failure; success reports connection health, not successful financial sync.
- **Responsive:** Connection cards with readable scopes/status; sensitive actions require confirmation.

## 23. User management

Route: `/t/:tenantSlug/settings/members`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Settings / Members                   [Invite member]  |
|                       | [Active] [Pending] [Suspended] [Search]                |
|                       | Name/contact* | Role/scope | Status | Last activity    |
|                       | ...           | ...        | ...    | ...              |
|                       | Selected member detail / grant history                 |
+-----------------------+--------------------------------------------------------+
```

- **Content hierarchy:** Member status filters, table, selected membership details and invitation activity.
- **Actions:** Invite/resend/revoke, change role/scope within grant ceiling, deactivate, revoke sessions if allowed.
- **Data table/form:** Member/invitation table; expose minimum identity information; role descriptions.
- **Modal:** Invite form; confirm suspension/role elevation/revocation/ownership transfer; include effect and last-owner guard.
- **States:** Empty team offers invite if authorized; expired invite can be resent; conflict explains grant ceiling; success confirms sessions revoke within policy.
- **Responsive:** Member cards; actions in clearly labeled accessible menu; invite form is a short page/drawer.

## 24. Organization settings

Route: `/t/:tenantSlug/settings`.

```text
+--------------------------------------------------------------------------------+
| APP HEADER                                                                     |
+-----------------------+--------------------------------------------------------+
| SIDEBAR               | Settings                                              |
|                       | [Organization profile] [Members and roles]            |
|                       | [Workflow preferences*] [Integrations*]                |
|                       |--------------------------------------------------------|
|                       | Selected section                                       |
|                       | Current values | Edit fields | Version/effective date  |
|                       | [Save changes] [Cancel] [View history]                 |
+-----------------------+--------------------------------------------------------+
```

- **Content hierarchy:** Capability-filtered settings index, selected shallow section, edit form and history.
- **Actions:** Update supported profile/preferences; open membership/role/integration screens.
- **Data table/form:** Organization profile, base currency/preset only where approved, versioned configuration; settings not granted are not shown.
- **Modal:** Confirm high-impact setting publication; warn before leaving dirty form.
- **States:** Loading permissions before controls; empty means no configurable sections or default settings; validation/stale version preserves draft; success confirms version and audit.
- **Responsive:** Stacked setting cards/forms; avoid deep nested menus; save action remains reachable.

## 25. Administration dashboard

Separate platform staff application; route/origin TBD. Not part of customer tenant sidebar.

```text
+--------------------------------------------------------------------------------+
| STAFF HEADER: Staff identity | Environment | MFA/session | Sign out           |
+-----------------------+--------------------------------------------------------+
| STAFF NAV             | Platform operations                                    |
| Operations             | Service/queue/storage health (operational metrics)     |
| Tenant lifecycle*      | Alerts | Recent operational events | [View details]  |
| Support grants*        | No customer financial data by default                 |
| Audit                  | Support grant request: reason | tenant | duration     |
|                       | [Request restricted access]                            |
+-----------------------+--------------------------------------------------------+
```

- **Header/sidebar:** Separate staff identity and navigation; no customer workspace context unless an explicit support grant is active.
- **Content hierarchy:** Service health and operational status; tenant lifecycle controls and support grants separated from financial product work.
- **Main information area:** Low-cardinality operational signals; customer data is absent by default.
- **Actions:** Inspect health, run approved operational task, request/revoke scoped support grant.
- **Data table/form:** Operational events and grant audit; tenant financial contents are never a default dashboard widget.
- **Modal:** Elevated action requires justification, scope, duration and confirmation; dual control where policy requires.
- **States:** Staff session/MFA loading; empty alert state; authorization failures are explicit; success shows job/grant status, actor, scope and expiry.
- **Responsive:** Operational tables adapt to labeled cards; elevated access review may be desktop-only if approved security policy requires.

