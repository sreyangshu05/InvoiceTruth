"""PayMatch metrics and observability.

P11-040 — Performance, Reliability & Operational Observability

Provides Prometheus metrics, structured logging, and health checks for PayMatch.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from functools import wraps
from time import perf_counter
from typing import Any

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.core.logging import get_logger
from invoicetruth.paymatch.domain.models import (
    BankTransaction,
    PaymentObligation,
    PaymentRecord,
    ReconciliationException,
)

logger = get_logger()

# Custom registry for PayMatch metrics
PAYMATCH_REGISTRY = CollectorRegistry()

# =============================================================================
# COUNTERS
# =============================================================================

payments_created_total = Counter(
    "paymatch_payments_created_total",
    "Total number of payment records created",
    ["organization_id", "payment_method", "currency"],
    registry=PAYMATCH_REGISTRY,
)

payments_approved_total = Counter(
    "paymatch_payments_approved_total",
    "Total number of payments approved",
    ["organization_id"],
    registry=PAYMATCH_REGISTRY,
)

payments_executed_total = Counter(
    "paymatch_payments_executed_total",
    "Total number of payments executed",
    ["organization_id", "status"],
    registry=PAYMATCH_REGISTRY,
)

payments_allocated_total = Counter(
    "paymatch_payments_allocated_total",
    "Total number of payment allocations created",
    ["organization_id"],
    registry=PAYMATCH_REGISTRY,
)

obligations_created_total = Counter(
    "paymatch_obligations_created_total",
    "Total number of payment obligations created",
    ["organization_id", "source_type"],
    registry=PAYMATCH_REGISTRY,
)

bank_statements_uploaded_total = Counter(
    "paymatch_bank_statements_uploaded_total",
    "Total number of bank statements uploaded",
    ["organization_id", "import_source"],
    registry=PAYMATCH_REGISTRY,
)

bank_transactions_imported_total = Counter(
    "paymatch_bank_transactions_imported_total",
    "Total number of bank transactions imported",
    ["organization_id"],
    registry=PAYMATCH_REGISTRY,
)

reconciliation_sessions_run_total = Counter(
    "paymatch_reconciliation_sessions_run_total",
    "Total number of reconciliation sessions run",
    ["organization_id", "status"],
    registry=PAYMATCH_REGISTRY,
)

reconciliation_matches_created_total = Counter(
    "paymatch_reconciliation_matches_created_total",
    "Total number of reconciliation matches created",
    ["organization_id", "match_type", "status"],
    registry=PAYMATCH_REGISTRY,
)

reconciliation_exceptions_created_total = Counter(
    "paymatch_reconciliation_exceptions_created_total",
    "Total number of reconciliation exceptions created",
    ["organization_id", "exception_type"],
    registry=PAYMATCH_REGISTRY,
)

settlements_verified_total = Counter(
    "paymatch_settlements_verified_total",
    "Total number of settlements verified",
    ["organization_id"],
    registry=PAYMATCH_REGISTRY,
)

refunds_created_total = Counter(
    "paymatch_refunds_created_total",
    "Total number of refunds created",
    ["organization_id", "refund_type"],
    registry=PAYMATCH_REGISTRY,
)

reversals_created_total = Counter(
    "paymatch_reversals_created_total",
    "Total number of reversals created",
    ["organization_id", "reversal_type"],
    registry=PAYMATCH_REGISTRY,
)

chargebacks_created_total = Counter(
    "paymatch_chargebacks_created_total",
    "Total number of chargebacks created",
    ["organization_id"],
    registry=PAYMATCH_REGISTRY,
)

fees_detected_total = Counter(
    "paymatch_fees_detected_total",
    "Total number of fees detected in bank statements",
    ["organization_id"],
    registry=PAYMATCH_REGISTRY,
)

manual_matches_created_total = Counter(
    "paymatch_manual_matches_created_total",
    "Total number of manual matches created",
    ["organization_id", "target_type"],
    registry=PAYMATCH_REGISTRY,
)

# =============================================================================
# HISTOGRAMS
# =============================================================================

payment_processing_duration_seconds = Histogram(
    "paymatch_payment_processing_duration_seconds",
    "Time spent processing payments",
    ["organization_id", "operation"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
    registry=PAYMATCH_REGISTRY,
)

reconciliation_duration_seconds = Histogram(
    "paymatch_reconciliation_duration_seconds",
    "Time spent running reconciliation",
    ["organization_id"],
    buckets=(0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0, 120.0),
    registry=PAYMATCH_REGISTRY,
)

bank_statement_import_duration_seconds = Histogram(
    "paymatch_bank_statement_import_duration_seconds",
    "Time spent importing bank statements",
    ["organization_id", "import_source"],
    buckets=(1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0),
    registry=PAYMATCH_REGISTRY,
)

matching_engine_duration_seconds = Histogram(
    "paymatch_matching_engine_duration_seconds",
    "Time spent in matching engine per transaction",
    ["organization_id"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5),
    registry=PAYMATCH_REGISTRY,
)

settlement_verification_duration_seconds = Histogram(
    "paymatch_settlement_verification_duration_seconds",
    "Time spent verifying settlements",
    ["organization_id"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
    registry=PAYMATCH_REGISTRY,
)

# =============================================================================
# GAUGES
# =============================================================================

open_obligations_gauge = Gauge(
    "paymatch_open_obligations",
    "Number of open payment obligations",
    ["organization_id"],
    registry=PAYMATCH_REGISTRY,
)

overdue_obligations_gauge = Gauge(
    "paymatch_overdue_obligations",
    "Number of overdue payment obligations",
    ["organization_id"],
    registry=PAYMATCH_REGISTRY,
)

total_outstanding_amount_gauge = Gauge(
    "paymatch_total_outstanding_amount",
    "Total outstanding amount across all obligations",
    ["organization_id", "currency"],
    registry=PAYMATCH_REGISTRY,
)

pending_reconciliation_gauge = Gauge(
    "paymatch_pending_reconciliation_transactions",
    "Number of unreconciled bank transactions",
    ["organization_id"],
    registry=PAYMATCH_REGISTRY,
)

unidentified_transactions_gauge = Gauge(
    "paymatch_unidentified_transactions",
    "Number of uncategorized and unreconciled transactions",
    ["organization_id"],
    registry=PAYMATCH_REGISTRY,
)

settlement_pending_gauge = Gauge(
    "paymatch_settlement_pending",
    "Number of payments pending settlement",
    ["organization_id"],
    registry=PAYMATCH_REGISTRY,
)

open_exceptions_gauge = Gauge(
    "paymatch_open_exceptions",
    "Number of open reconciliation exceptions",
    ["organization_id"],
    registry=PAYMATCH_REGISTRY,
)

# =============================================================================
# METRICS HELPERS
# =============================================================================


def record_payment_created(organization_id: str, payment_method: str, currency: str) -> None:
    payments_created_total.labels(
        organization_id=organization_id, payment_method=payment_method, currency=currency
    ).inc()


def record_payment_approved(organization_id: str) -> None:
    payments_approved_total.labels(organization_id=organization_id).inc()


def record_payment_executed(organization_id: str, status: str) -> None:
    payments_executed_total.labels(organization_id=organization_id, status=status).inc()


def record_allocation_created(organization_id: str) -> None:
    payments_allocated_total.labels(organization_id=organization_id).inc()


def record_obligation_created(organization_id: str, source_type: str) -> None:
    obligations_created_total.labels(organization_id=organization_id, source_type=source_type).inc()


def record_bank_statement_uploaded(organization_id: str, import_source: str) -> None:
    bank_statements_uploaded_total.labels(
        organization_id=organization_id, import_source=import_source
    ).inc()


def record_bank_transactions_imported(organization_id: str, count: int) -> None:
    bank_transactions_imported_total.labels(organization_id=organization_id).inc(count)


def record_reconciliation_session(organization_id: str, status: str, duration: float) -> None:
    reconciliation_sessions_run_total.labels(organization_id=organization_id, status=status).inc()
    reconciliation_duration_seconds.labels(organization_id=organization_id).observe(duration)


def record_match_created(organization_id: str, match_type: str, status: str) -> None:
    reconciliation_matches_created_total.labels(
        organization_id=organization_id, match_type=match_type, status=status
    ).inc()


def record_exception_created(organization_id: str, exception_type: str) -> None:
    reconciliation_exceptions_created_total.labels(
        organization_id=organization_id, exception_type=exception_type
    ).inc()


def record_settlement_verified(organization_id: str, duration: float) -> None:
    settlements_verified_total.labels(organization_id=organization_id).inc()
    settlement_verification_duration_seconds.labels(organization_id=organization_id).observe(
        duration
    )


def record_refund_created(organization_id: str, refund_type: str) -> None:
    refunds_created_total.labels(organization_id=organization_id, refund_type=refund_type).inc()


def record_reversal_created(organization_id: str, reversal_type: str) -> None:
    reversals_created_total.labels(
        organization_id=organization_id, reversal_type=reversal_type
    ).inc()


def record_chargeback_created(organization_id: str) -> None:
    chargebacks_created_total.labels(organization_id=organization_id).inc()


def record_fees_detected(organization_id: str) -> None:
    fees_detected_total.labels(organization_id=organization_id).inc()


def record_manual_match(organization_id: str, target_type: str) -> None:
    manual_matches_created_total.labels(
        organization_id=organization_id, target_type=target_type
    ).inc()


def record_bank_statement_import_duration(
    organization_id: str, import_source: str, duration: float
) -> None:
    bank_statement_import_duration_seconds.labels(
        organization_id=organization_id, import_source=import_source
    ).observe(duration)


def record_matching_engine_duration(organization_id: str, duration: float) -> None:
    matching_engine_duration_seconds.labels(organization_id=organization_id).observe(duration)


def update_gauges_from_db(session: Session, organization_id: str) -> None:
    """Update gauge metrics from database state."""
    try:
        # Open obligations
        open_count = (
            session.scalar(
                select(func.count(PaymentObligation.id)).where(
                    PaymentObligation.organization_id == organization_id,
                    PaymentObligation.is_deleted.is_(False),
                    PaymentObligation.status.in_(["open", "partially_paid"]),
                )
            )
            or 0
        )
        open_obligations_gauge.labels(organization_id=organization_id).set(open_count)

        # Overdue obligations
        overdue_count = (
            session.scalar(
                select(func.count(PaymentObligation.id)).where(
                    PaymentObligation.organization_id == organization_id,
                    PaymentObligation.is_deleted.is_(False),
                    PaymentObligation.status.in_(["open", "partially_paid"]),
                    PaymentObligation.due_date < datetime.now(UTC),
                )
            )
            or 0
        )
        overdue_obligations_gauge.labels(organization_id=organization_id).set(overdue_count)

        # Total outstanding by currency
        outstanding_results = session.execute(
            select(PaymentObligation.currency, func.sum(PaymentObligation.outstanding_amount))
            .where(
                PaymentObligation.organization_id == organization_id,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partially_paid"]),
            )
            .group_by(PaymentObligation.currency)
        ).all()
        for currency, amount in outstanding_results:
            total_outstanding_amount_gauge.labels(
                organization_id=organization_id, currency=currency
            ).set(float(amount or 0))

        # Pending reconciliation
        pending_count = (
            session.scalar(
                select(func.count(BankTransaction.id)).where(
                    BankTransaction.organization_id == organization_id,
                    BankTransaction.is_deleted.is_(False),
                    BankTransaction.is_reconciled.is_(False),
                )
            )
            or 0
        )
        pending_reconciliation_gauge.labels(organization_id=organization_id).set(pending_count)

        # Unidentified transactions
        unidentified_count = (
            session.scalar(
                select(func.count(BankTransaction.id)).where(
                    BankTransaction.organization_id == organization_id,
                    BankTransaction.is_deleted.is_(False),
                    BankTransaction.category_id.is_(None),
                    BankTransaction.is_reconciled.is_(False),
                )
            )
            or 0
        )
        unidentified_transactions_gauge.labels(organization_id=organization_id).set(
            unidentified_count
        )

        # Settlement pending
        settlement_pending_count = (
            session.scalar(
                select(func.count(PaymentRecord.id)).where(
                    PaymentRecord.organization_id == organization_id,
                    PaymentRecord.is_deleted.is_(False),
                    PaymentRecord.status.in_(["initiated", "processing", "authorized"]),
                )
            )
            or 0
        )
        settlement_pending_gauge.labels(organization_id=organization_id).set(
            settlement_pending_count
        )

        # Open exceptions
        exceptions_count = (
            session.scalar(
                select(func.count(ReconciliationException.id)).where(
                    ReconciliationException.organization_id == organization_id,
                    ReconciliationException.status.not_in(
                    ["resolved", "waived", "false_positive"]
                ),
                )
            )
            or 0
        )
        open_exceptions_gauge.labels(organization_id=organization_id).set(exceptions_count)

    except Exception as e:
        logger.error("Failed to update gauges", organization_id=organization_id, error=str(e))


# =============================================================================
# DECORATORS
# =============================================================================


def observe_duration(histogram: Histogram, labels: dict[str, str] = None):
    """Decorator to observe function execution duration."""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                duration = perf_counter() - start
                if labels:
                    histogram.labels(**labels).observe(duration)
                else:
                    histogram.observe(duration)

        return wrapper

    return decorator


# =============================================================================
# METRICS ENDPOINT HELPER
# =============================================================================


def generate_paymatch_metrics() -> bytes:
    """Generate Prometheus metrics in text format."""
    return generate_latest(PAYMATCH_REGISTRY)


def get_metrics_content_type() -> str:
    """Get the content type for Prometheus metrics."""
    return "text/plain; version=0.0.4; charset=utf-8"


# =============================================================================
# HEALTH CHECK HELPERS
# =============================================================================


async def check_paymatch_health(session: Session, organization_id: str) -> dict[str, Any]:
    """Comprehensive health check for PayMatch module."""
    from datetime import timedelta

    health = {
        "status": "healthy",
        "checks": {},
        "timestamp": datetime.now(UTC).isoformat(),
    }

    issues = []

    # Check for stuck payments
    stuck_payments = (
        session.scalar(
            select(func.count(PaymentRecord.id)).where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.status.in_(["initiated", "processing"]),
                PaymentRecord.processing_started_at < datetime.now(UTC) - timedelta(hours=24),
            )
        )
        or 0
    )

    if stuck_payments > 0:
        issues.append(f"{stuck_payments} payments stuck in processing for >24h")
        health["checks"]["stuck_payments"] = "warning"
    else:
        health["checks"]["stuck_payments"] = "ok"

    # Check for old unreconciled transactions
    old_unreconciled = (
        session.scalar(
            select(func.count(BankTransaction.id)).where(
                BankTransaction.organization_id == organization_id,
                BankTransaction.is_deleted.is_(False),
                BankTransaction.is_reconciled.is_(False),
                BankTransaction.transaction_date < datetime.now(UTC) - timedelta(days=90),
            )
        )
        or 0
    )

    if old_unreconciled > 100:
        issues.append(f"{old_unreconciled} transactions unreconciled for >90 days")
        health["checks"]["old_unreconciled"] = "warning"
    else:
        health["checks"]["old_unreconciled"] = "ok"

    # Check for unresolved exceptions
    open_exceptions = (
        session.scalar(
            select(func.count(ReconciliationException.id)).where(
                ReconciliationException.organization_id == organization_id,
                ReconciliationException.status.not_in(
                    ["resolved", "waived", "false_positive"]
                ),
                ReconciliationException.created_at < datetime.now(UTC) - timedelta(days=7),
            )
        )
        or 0
    )

    if open_exceptions > 10:
        issues.append(f"{open_exceptions} exceptions unresolved for >7 days")
        health["checks"]["old_exceptions"] = "warning"
    else:
        health["checks"]["old_exceptions"] = "ok"

    # Check for pending settlements
    pending_settlements = (
        session.scalar(
            select(func.count(PaymentRecord.id)).where(
                PaymentRecord.organization_id == organization_id,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.status.in_(["initiated", "processing", "authorized"]),
                PaymentRecord.processing_started_at < datetime.now(UTC) - timedelta(hours=48),
            )
        )
        or 0
    )

    if pending_settlements > 0:
        issues.append(f"{pending_settlements} settlements pending for >48h")
        health["checks"]["pending_settlements"] = "warning"
    else:
        health["checks"]["pending_settlements"] = "ok"

    if issues:
        health["status"] = "degraded"
        health["issues"] = issues

    return health
