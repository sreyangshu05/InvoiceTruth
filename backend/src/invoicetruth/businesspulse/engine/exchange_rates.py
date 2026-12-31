"""BusinessPulse Exchange Rate Service.

P15-005 — Exchange Rate Service for multi-currency metric calculations.

Provides exchange rate fetching with support for:
- Manual override rates (organization-specific)
- ECB daily rates (European Central Bank)
- External FX API providers
- Caching with TTL
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, text
from sqlalchemy.orm import Session

from invoicetruth.core.errors import AppError


class ExchangeRateService:
    """Service for fetching and managing exchange rates."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._cache: dict[str, tuple[Decimal, datetime]] = {}

    def get_rate(
        self,
        from_currency: str,
        to_currency: str,
        rate_date: datetime | date,
    ) -> Decimal:
        """Get exchange rate from -> to for a given date.

        Args:
            from_currency: Source currency (ISO 4217)
            to_currency: Target currency (ISO 4217)
            rate_date: Date for the rate (uses date portion)

        Returns:
            Exchange rate as Decimal (1 from_currency = X to_currency)

        Raises:
            AppError: If no rate available
        """
        if isinstance(rate_date, datetime):
            rate_date = rate_date.date()

        if from_currency == to_currency:
            return Decimal("1.000000")

        cache_key = f"{from_currency}_{to_currency}_{rate_date}"
        if cache_key in self._cache:
            cached_rate, cached_at = self._cache[cache_key]
            if (datetime.now() - cached_at).total_seconds() < 3600:  # 1 hour cache
                return cached_rate

        # Priority 1: Manual override (organization-specific)
        rate = self._get_manual_rate(from_currency, to_currency, rate_date)
        if rate:
            self._cache[cache_key] = (rate, datetime.now())
            return rate

        # Priority 2: ECB daily rates
        rate = self._get_ecb_rate(from_currency, to_currency, rate_date)
        if rate:
            self._cache[cache_key] = (rate, datetime.now())
            return rate

        # Priority 3: Cross-rate via USD (if both have USD rates)
        rate = self._get_cross_rate(from_currency, to_currency, rate_date)
        if rate:
            self._cache[cache_key] = (rate, datetime.now())
            return rate

        # No rate available
        raise AppError(
            status=500,
            code="exchange_rate_unavailable",
            title="Exchange rate unavailable",
            detail=f"No exchange rate found for {from_currency} -> {to_currency} on {rate_date}",
        )

    def _get_manual_rate(
        self, from_currency: str, to_currency: str, rate_date: date
    ) -> Decimal | None:
        """Get rate from manual override table (organization-specific)."""
        # Query fx_rates table for manual overrides
        # Table structure: from_currency, to_currency, rate, rate_date, organization_id,
        # set_by_user_id
        try:
            query = text("""
                SELECT rate FROM fx_rates
                WHERE from_currency = :from_curr
                AND to_currency = :to_curr
                AND rate_date = :rate_date
                ORDER BY created_at DESC
                LIMIT 1
            """)
            result = self._session.execute(
                query,
                {
                    "from_curr": from_currency,
                    "to_curr": to_currency,
                    "rate_date": rate_date,
                },
            ).scalar()
            return Decimal(str(result)) if result else None
        except Exception:
            # Table may not exist yet
            return None

    def _get_ecb_rate(
        self, from_currency: str, to_currency: str, rate_date: date
    ) -> Decimal | None:
        """Get rate from ECB daily rates table."""
        # ECB publishes rates against EUR
        # If we have both from_currency and to_currency rates vs EUR, we can compute cross-rate
        try:
            # Try direct rate first
            query = text("""
                SELECT rate FROM ecb_rates
                WHERE currency = :currency
                AND rate_date = :rate_date
                LIMIT 1
            """)

            # Get from_currency -> EUR rate
            if from_currency == "EUR":
                from_rate = Decimal("1.000000")
            else:
                from_result = self._session.execute(
                    query,
                    {
                        "currency": from_currency,
                        "rate_date": rate_date,
                    },
                ).scalar()
                if not from_result:
                    return None
                from_rate = Decimal(str(from_result))

            # Get to_currency -> EUR rate
            if to_currency == "EUR":
                to_rate = Decimal("1.000000")
            else:
                to_result = self._session.execute(
                    query,
                    {
                        "currency": to_currency,
                        "rate_date": rate_date,
                    },
                ).scalar()
                if not to_result:
                    return None
                to_rate = Decimal(str(to_result))

            # Calculate cross-rate: from_currency -> to_currency
            # from_currency/EUR * EUR/to_currency = from_currency/to_currency
            # to_currency = amount_in_from * (from_rate / to_rate)
            return (from_rate / to_rate).quantize(Decimal("0.000001"))

        except Exception:
            return None

    def _get_cross_rate(
        self, from_currency: str, to_currency: str, rate_date: date
    ) -> Decimal | None:
        """Get cross-rate via USD as intermediate."""
        try:
            # Try from_currency -> USD -> to_currency
            usd_query = text("""
                SELECT rate FROM ecb_rates
                WHERE currency = :currency
                AND rate_date = :rate_date
                LIMIT 1
            """)

            # Get USD rate for both currencies
            from_usd = self._session.execute(
                usd_query,
                {
                    "currency": from_currency,
                    "rate_date": rate_date,
                },
            ).scalar()

            to_usd = self._session.execute(
                usd_query,
                {
                    "currency": to_currency,
                    "rate_date": rate_date,
                },
            ).scalar()

            if from_usd and to_usd:
                from_rate = Decimal(str(from_usd))
                to_rate = Decimal(str(to_usd))
                # from_currency/USD * USD/to_currency
                return (from_rate / to_rate).quantize(Decimal("0.000001"))

        except Exception:
            pass
        return None

    def set_manual_rate(
        self,
        from_currency: str,
        to_currency: str,
        rate: Decimal,
        rate_date: date,
        organization_id: UUID,
        set_by_user_id: UUID,
    ) -> None:
        """Set a manual exchange rate override for an organization."""
        from sqlalchemy import (
            Column,
            Date,
            ForeignKeyConstraint,
            Index,
            Numeric,
            String,
            Table,
            UniqueConstraint,
        )
        from sqlalchemy.dialects.postgresql import UUID as PG_UUID

        from invoicetruth.businesspulse.domain.models import Base

        # Ensure fx_rates table exists (would be created in migration)
        Table(
            "fx_rates",
            Base.metadata,
            Column("id", PG_UUID(as_uuid=True), primary_key=True),
            Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
            Column("from_currency", String(3), nullable=False),
            Column("to_currency", String(3), nullable=False),
            Column("rate", Numeric(precision=18, scale=6), nullable=False),
            Column("rate_date", Date(), nullable=False),
            Column("set_by_user_id", PG_UUID(as_uuid=True), nullable=False),
            Column("created_at", DateTime(timezone=True), server_default=text("now()")),
            ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
            ForeignKeyConstraint(["set_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            UniqueConstraint(
                "organization_id",
                "from_currency",
                "to_currency",
                "rate_date",
                name="uq_fx_rates_org_currencies_date",
            ),
            Index("ix_fx_rates_org_date", "organization_id", "rate_date"),
        )

        # Upsert the rate
        upsert_query = text("""
            INSERT INTO fx_rates (
                organization_id, from_currency, to_currency, rate, rate_date, set_by_user_id
            )
            VALUES (:org_id, :from_curr, :to_curr, :rate, :rate_date, :user_id)
            ON CONFLICT (organization_id, from_currency, to_currency, rate_date)
            DO UPDATE SET rate = EXCLUDED.rate, set_by_user_id = EXCLUDED.set_by_user_id
        """)
        self._session.execute(
            upsert_query,
            {
                "org_id": organization_id,
                "from_curr": from_currency,
                "to_curr": to_currency,
                "rate": rate,
                "rate_date": rate_date,
                "user_id": set_by_user_id,
            },
        )
        self._session.flush()

    def get_rate_history(
        self,
        from_currency: str,
        to_currency: str,
        start_date: date,
        end_date: date,
        organization_id: UUID | None = None,
    ) -> list[dict[str, Any]]:
        """Get historical exchange rates for a currency pair."""
        query = text("""
            SELECT rate_date, rate, organization_id
            FROM ecb_rates
            WHERE currency IN (:from_curr, :to_curr)
            AND rate_date BETWEEN :start_date AND :end_date
            ORDER BY rate_date
        """)
        results = self._session.execute(
            query,
            {
                "from_curr": from_currency,
                "to_curr": to_currency,
                "start_date": start_date,
                "end_date": end_date,
            },
        ).fetchall()

        # Build daily rates for both currencies
        from_rates = {
            r.rate_date: Decimal(str(r.rate)) for r in results if r.currency == from_currency
        }
        to_rates = {r.rate_date: Decimal(str(r.rate)) for r in results if r.currency == to_currency}

        # Build cross-rate history
        all_dates = sorted(set(from_rates.keys()) | set(to_rates.keys()))
        history = []
        for d in all_dates:
            if d in from_rates and d in to_rates:
                from_rate = from_rates[d] if from_currency != "EUR" else Decimal("1.000000")
                to_rate = to_rates[d] if to_currency != "EUR" else Decimal("1.000000")
                cross_rate = (from_rate / to_rate).quantize(Decimal("0.000001"))
                history.append(
                    {
                        "rate_date": d.isoformat(),
                        "rate": str(cross_rate),
                        "from_currency": from_currency,
                        "to_currency": to_currency,
                    }
                )

        return history

    def clear_cache(self) -> None:
        """Clear the rate cache."""
        self._cache.clear()
