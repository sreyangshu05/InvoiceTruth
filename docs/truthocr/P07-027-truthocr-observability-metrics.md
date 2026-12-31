# P07-027 — TruthOCR Observability and Operational Diagnostics

**Status:** Metrics scaffolding exists; operational telemetry and SLOs are not verified.

## Current state

The repository includes Prometheus metric helpers and application health endpoints. No live deployment has exposed or scraped the metrics in this validation. Provider usage, latency, failure rates, accuracy, and uptime are not measured because no provider or production evaluation corpus is configured.

## Operational metrics to implement and validate

- Job/stage counts and durations by bounded stage/status labels.
- Queue age, retries, dead letters and cancellation outcomes.
- Provider request counts, latency, timeout/rate-limit/failure classes and configured cost estimates.
- Scanner outcomes and quarantine duration.
- Review/correction counts without recording financial document contents.
- Service/database/object storage readiness.

Never add document text, field values, credentials, tokens, or raw provider responses to metric labels or logs. Tenant identifiers can create high cardinality and should not be emitted as unbounded labels.

## SLO and threshold policy

No numeric accuracy, latency, cost, or uptime SLO is approved by implementation evidence. Earlier generated thresholds in this file were examples, not measured or accepted production targets, and have been removed. Establish targets only after provider selection, a representative approved evaluation set, and deployed measurements.

## Required validation

Start API/worker with PostgreSQL and object storage, verify readiness and metric exposition, scrape metrics, trigger safe synthetic success/failure/retry cases, and confirm alert behavior. Review logs/metrics for sensitive values and high-cardinality labels.
