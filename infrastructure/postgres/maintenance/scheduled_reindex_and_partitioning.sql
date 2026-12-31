-- Scheduled PostgreSQL maintenance & audit retention blueprint for InvoiceTruth.
-- Run via pg_cron or an external maintenance job with least-privilege ops credentials.

-- 1. Concurrent index rebuilds to prevent bloat from frequent updated_at writes.
REINDEX TABLE CONCURRENTLY purchase_orders;
REINDEX TABLE CONCURRENTLY purchase_invoices;
REINDEX TABLE CONCURRENTLY verification_findings;
REINDEX TABLE CONCURRENTLY shipments;
REINDEX TABLE CONCURRENTLY delivery_events;

-- 2. Reference monthly range-partitioned append-only audit table pattern.
-- Apply during planned migration window when enabling partitioned archival.
CREATE TABLE IF NOT EXISTS audit_events_partitioned (
    id uuid NOT NULL,
    organization_id uuid NOT NULL,
    event_type varchar(128) NOT NULL,
    actor_user_id uuid,
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    occurred_at timestamptz NOT NULL,
    PRIMARY KEY (id, occurred_at)
) PARTITION BY RANGE (occurred_at);

-- Enforce immutability (WORM-style guard against UPDATE/DELETE in Postgres).
CREATE OR REPLACE FUNCTION prevent_audit_mutation()
RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'Audit events are immutable (append-only WORM policy)';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_events_partitioned_immutable ON audit_events_partitioned;
CREATE TRIGGER trg_audit_events_partitioned_immutable
    BEFORE UPDATE OR DELETE ON audit_events_partitioned
    FOR EACH ROW EXECUTE FUNCTION prevent_audit_mutation();
