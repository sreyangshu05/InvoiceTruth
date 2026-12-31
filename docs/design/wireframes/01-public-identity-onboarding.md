# Wireframes 01 - Public, Identity and Onboarding

Low-fidelity structural concepts only. Public marketing pages are TBD; application identity and onboarding are V1 subject to the selected identity provider and policy.

## 1. Landing page — public marketing (TBD)

```text
+--------------------------------------------------------------------+
| BRAND                              Product  Security  Sign in     |
+--------------------------------------------------------------------+
| H1: AP evidence, connected to the records behind it                |
| One-sentence value statement                                       |
| [Request information]* [Sign in]                                   |
+--------------------------------------------------------------------+
| HOW IT WORKS: 1. Capture  ->  2. Review evidence  ->  3. Resolve   |
|     [short, factual explanation; no unsupported performance claim] |
+--------------------------------------------------------------------+
| CORE CAPABILITIES                                                  |
| Documents | PO / delivery | Reconciliation | Audit evidence        |
+--------------------------------------------------------------------+
| SECURITY / PRIVACY SUMMARY (approved claims only)                  |
+--------------------------------------------------------------------+
| FOOTER: Privacy | Terms | Contact                                  |
+--------------------------------------------------------------------+
*Only if contact flow is approved.
```

- **Header:** Public brand/header; no tenant selector or authenticated sidebar.
- **Sidebar/content hierarchy:** No sidebar. Value proposition, workflow, approved trust information, CTA, footer.
- **Main information area:** Text-led workflow summary; any diagram is non-decorative and does not imply a match proves delivery/payment.
- **Actions:** Sign-in; approved contact/request CTA; public product/security/legal navigation.
- **Data table/form:** None.
- **Modal:** None by default; avoid blocking signup modal.
- **States:** Static content loading is minimal; unavailable public content shows a safe retry/contact route; no customer-specific data.
- **Responsive:** Header collapses to accessible menu, content stacks, CTA remains visible, no meaning communicated only by animation.

## 2. Registration — application entry

Proposed route: `/register` (not in the current canonical route table; confirm route before implementation).

```text
+----------------------------------------------------+
| BRAND                                      Sign in |
+----------------------------------------------------+
| Create your InvoiceTruth account                   |
| [ Continue with approved identity provider ]       |
| ---------------- or ------------------------------ |
| Email / phone                                      |
| [___________________________________________]      |
| Verification method / consent details              |
| [ Create account / Send verification ]             |
| Already have an account? Sign in                   |
| Privacy notice and Terms links                     |
+----------------------------------------------------+
```

- **Header:** Minimal public identity header; no sidebar.
- **Content hierarchy:** Account purpose, approved identity methods, contact/verification form, legal links.
- **Main information area:** One focused form; organization creation follows verified identity rather than being mixed into registration.
- **Actions:** Continue with provider or submit verification request; sign-in link.
- **Data table/form:** Contact/identity fields only; no organization financial data.
- **Modal:** None. Consent/terms should be inline or accessible linked pages.
- **States:** Loading disables duplicate submit; empty shows identity choices; error is generic/non-enumerating with retry; success says verification sent, not account fully active.
- **Responsive:** Single column; appropriate mobile keyboard; no horizontal card layout.

## 3. Login

Route: `/login`.

```text
+----------------------------------------------------+
| BRAND                                      Help    |
+----------------------------------------------------+
| Sign in                                            |
| [ Continue with approved SSO ]                    |
| ---------------- or ------------------------------ |
| Email / phone       [________________________]     |
| Password / challenge[________________________]     |
| [ Sign in ]                                        |
| Forgot password?     Create account                |
| Invitation link? Open invitation                   |
+----------------------------------------------------+
```

- **Header:** Minimal public identity header; no tenant sidebar.
- **Content hierarchy:** Sign-in title, provider options, local method if supported, recovery/invitation links.
- **Main information area:** Single sign-in panel with accessible inline errors.
- **Actions:** Submit sign-in; initiate recovery; register; accept invite.
- **Data table/form:** Identity and password/challenge fields only.
- **Modal:** MFA/step-up challenge may use a focused dialog, with inline alternative if dialogs are inaccessible.
- **States:** Loading announces authentication; empty explains supported options; errors avoid account enumeration; success routes to onboarding, workspace chooser or authorized workspace.
- **Responsive:** Centered single column; focus order and mobile input modes validated.

## 4. Forgot password / account recovery

Route: `/recover` and optional `/recover/confirm`.

```text
+----------------------------------------------------+
| BRAND                                      Sign in |
+----------------------------------------------------+
| Recover access                                     |
| Enter the verified email or phone associated       |
| with your account                                  |
| [___________________________________________]      |
| [ Send recovery instructions ]                     |
|                                                    |
| Confirmation state:                                |
| If an account can be recovered, instructions       |
| were sent. Check the verified contact.             |
| [ Back to sign in ]                                |
+----------------------------------------------------+
```

- **Header:** Minimal auth header; no sidebar.
- **Content hierarchy:** Purpose, contact field, submit, generic confirmation and sign-in return.
- **Main information area:** Recovery form; confirmation replaces form after accepted request.
- **Actions:** Request recovery; complete valid one-time proof on confirmation route; return to sign-in.
- **Data table/form:** One contact field; confirmation may include new credential fields only if local login is enabled by the provider.
- **Modal:** None.
- **States:** Loading/rate limit; empty contact input; generic success regardless of account existence; invalid/expired proof offers a fresh request; error never reveals account presence.
- **Responsive:** One-column form with accessible labels and mobile-friendly keyboard.

## 5. Business onboarding

Routes: `/setup/organization`, `/setup/organization/profile`, `/setup/organization/members`, `/setup/complete`.

```text
+----------------------------------------------------------------------------------+
| BRAND          Setup progress: 1 Organization > 2 Profile > 3 Team > 4 Ready    |
+----------------------------------------------------------------------------------+
| CREATE ORGANIZATION / BUSINESS PROFILE                                           |
| Legal name               [________________________________________]             |
| Display name             [________________________________________]             |
| Organization URL/slug    [____________________]                                 |
| Country / jurisdiction   [Select________]  Base currency [Select____]           |
| Business preset          [Wholesale / Retail________]                           |
|                                                                                  |
| [Back]                                      [Save and continue]                  |
+----------------------------------------------------------------------------------+
| Optional next step: invite teammates with least-privilege roles                  |
+----------------------------------------------------------------------------------+
```

- **Header:** Authenticated setup header with organization context only after creation; no full sidebar before setup is complete.
- **Content hierarchy:** Stepper, current form, validation summary, back/continue actions. Team invitation may be a subsequent step with repeatable invite rows.
- **Main information area:** One step at a time; setup completion shows durable organization status and first supported action.
- **Actions:** Create organization, save profile, invite/skip, open Overview/upload.
- **Data table/form:** Organization identity, jurisdiction, base currency, supported preset, optional invites and approved role/scope.
- **Modal:** Confirmation only if abandoning incomplete setup; never confirm each ordinary field.
- **States:** Provisioning progress; duplicate slug/contact errors; failed provisioning allows idempotent retry; success only after required provisioning is durable.
- **Responsive:** Single-column steps, mobile select controls, preserve draft on network interruption.

