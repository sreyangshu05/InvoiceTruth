# Phase 04 Retention, Legal Holds, and Security Alerts

**Assessment date:** 2026-12-29  
**Disposition:** engineering controls implemented; organization-wide legal schedules and production routing remain deployment decisions.

## Evidence retention and legal holds

Evidence expiry is calculated only when an organization creates an active, versioned retention policy for that evidence category. Without a policy, expiry is unset and the application does not dispose of evidence. The expired-evidence endpoint is a review list; there is no automatic physical purge or archive job.

Policy changes create a new version and preserve prior versions. A policy cannot mark evidence exempt from a legal hold. A legal hold must have a validated scope and time bounds, is pending until a different authorized person approves it, and remains in force until its scheduled end or explicit release. Scope edits are limited to pending holds. Hold creation, approval, rejection, release, and scope changes are written to the append-only EvidenceVault audit table in the same database transaction as the change.

The code deliberately does not ship a universal retention number. For example, India’s CGST Act section 36 sets a 72-month period for records covered by that section, with a further rule when proceedings are pending; the GDPR separately requires storage limitation. Neither rule determines every InvoiceTruth record or every customer’s jurisdiction. A tenant’s authorized records owner must decide the applicable category, starting event, duration, exceptions, and hold procedure before enabling a policy. [CBIC CGST Act, section 36](https://cbic-gst.gov.in/hindi/CGST-bill-e.html) · [GDPR, Article 5](https://eur-lex.europa.eu/eli/2016/679/oj/eng/)

Identity, administrative, module audit, and authentication-denial records are append-only. No purge, archive, or legal-hold-aware audit deletion job is implemented. Their current effective retention is indefinite. That is a preservation default, not a legally approved retention schedule; it must not be represented as compliance with a customer’s deletion or storage-limitation obligations. The append-only records must not be deleted until an approved archive and hold-aware disposal design is implemented.

## Authentication abuse alerts

Sensitive authentication endpoints use shared PostgreSQL request buckets. The first denied request per endpoint and keyed client bucket in a fixed window creates one durable denial event and attempts one email alert. The notification contains the route and trace ID, but not the source IP, credentials, or tokens. Delivery failure is logged without changing the `429` response.

Configure `INVOICETRUTH_EMAIL_SMTP_HOST`, `INVOICETRUTH_EMAIL_FROM_ADDRESS`, and `INVOICETRUTH_SECURITY_ALERT_EMAIL_TO` to enable delivery. Production settings fail startup if the SMTP host, sender, or destination is absent. Local development can use the repository’s loopback mailbox at no cost. Alert delivery is not a substitute for an independently monitored incident channel.

## Trusted proxy addresses

`INVOICETRUTH_TRUSTED_PROXY_IPS` is an explicit comma-separated IP/CIDR allowlist. Forwarded client-address headers are ignored unless a proxy address is listed. Wildcard trust is rejected. Leave the value empty when the API is reached directly. A deployment operator must enter the actual reverse-proxy addresses before relying on forwarded client IPs for rate-limit attribution; this repository does not guess network topology.

## Remaining decisions

- Product/Security and the tenant records owner must ratify category-specific retention periods and legal-hold handling for their jurisdiction and contracts.
- Audit logs need a documented, approved schedule plus an archive and hold-aware purge mechanism before finite retention can be enforced.
- Production must provide its SMTP destination and exact trusted-proxy CIDRs.
- The independent platform-staff provider remains fail-closed until a separately governed issuer and named staff identity/role are provisioned. Local bootstrap does not link identities by email.

