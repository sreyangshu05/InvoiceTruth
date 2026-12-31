"""Product & Plan Management Service.

P19-006 — SaaS Product & Plan Management Engine.
P19-007 — Pricing & Price Version Management.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.billing.domain.models import (
    Plan,
    PlanFeature,
    PlanLimit,
    Price,
    PriceTier,
    PriceVersion,
    Product,
)
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id


class ProductService:
    """Product and plan management service."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # =========================================================================
    # PRODUCTS
    # =========================================================================

    def create_product(
        self,
        name: str,
        type: str,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Product:
        """Create a new product."""
        if type not in ("saas", "usage", "feature", "addon"):
            raise AppError(
                status=400,
                code="invalid_product_type",
                title="Invalid product type",
                detail="Type must be one of: saas, usage, feature, addon",
            )

        product = Product(
            id=new_id(),
            name=name,
            type=type,
            description=description,
            metadata=metadata or {},
            status="active",
        )

        self._session.add(product)
        self._session.flush()
        return product

    def get_product(self, product_id: UUID) -> Product | None:
        """Get product by ID."""
        return self._session.get(Product, product_id)

    def list_products(
        self,
        status: str | None = None,
        type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Product]:
        """List products with optional filters."""
        query = select(Product)

        if status:
            query = query.where(Product.status == status)
        if type:
            query = query.where(Product.type == type)

        query = query.order_by(Product.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def update_product(
        self,
        product_id: UUID,
        name: str | None = None,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
        status: str | None = None,
    ) -> Product:
        """Update a product."""
        product = self.get_product(product_id)
        if not product:
            raise AppError(
                status=404,
                code="product_not_found",
                title="Product not found",
                detail="Product not found",
            )

        if name is not None:
            product.name = name
        if description is not None:
            product.description = description
        if metadata is not None:
            product.metadata = metadata
        if status is not None:
            if status not in ("active", "archived", "deprecated"):
                raise AppError(
                    status=400,
                    code="invalid_status",
                    title="Invalid status",
                    detail="Status must be one of: active, archived, deprecated",
                )
            product.status = status

        product.updated_at = datetime.now(UTC)
        self._session.flush()
        return product

    def archive_product(self, product_id: UUID) -> Product:
        """Archive a product."""
        return self.update_product(product_id, status="archived")

    # =========================================================================
    # PLANS
    # =========================================================================

    def create_plan(
        self,
        product_id: UUID,
        name: str,
        interval: str,
        interval_count: int = 1,
        trial_days: int = 0,
        features: dict[str, Any] | None = None,
        limits: dict[str, Any] | None = None,
        description: str | None = None,
        is_public: bool = True,
        sort_order: int = 0,
        created_by: UUID | None = None,
    ) -> Plan:
        """Create a new plan."""
        product = self.get_product(product_id)
        if not product:
            raise AppError(
                status=404,
                code="product_not_found",
                title="Product not found",
                detail="Product not found",
            )

        if interval not in ("day", "week", "month", "year", "custom"):
            raise AppError(
                status=400,
                code="invalid_interval",
                title="Invalid interval",
                detail="Interval must be one of: day, week, month, year, custom",
            )

        if interval_count <= 0:
            raise AppError(
                status=400,
                code="invalid_interval_count",
                title="Invalid interval count",
                detail="Interval count must be positive",
            )

        if trial_days < 0:
            raise AppError(
                status=400,
                code="invalid_trial_days",
                title="Invalid trial days",
                detail="Trial days cannot be negative",
            )

        plan = Plan(
            id=new_id(),
            product_id=product_id,
            name=name,
            description=description,
            interval=interval,
            interval_count=interval_count,
            trial_days=trial_days,
            features=features or {},
            limits=limits or {},
            version=1,
            is_public=is_public,
            sort_order=sort_order,
            status="draft",
            created_by=created_by or UUID("00000000-0000-0000-0000-000000000000"),
        )

        self._session.add(plan)
        self._session.flush()
        return plan

    def get_plan(self, plan_id: UUID) -> Plan | None:
        """Get plan by ID."""
        return self._session.get(Plan, plan_id)

    def list_plans(
        self,
        product_id: UUID | None = None,
        status: str | None = None,
        is_public: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Plan]:
        """List plans with optional filters."""
        query = select(Plan)

        if product_id:
            query = query.where(Plan.product_id == product_id)
        if status:
            query = query.where(Plan.status == status)
        if is_public is not None:
            query = query.where(Plan.is_public == is_public)

        query = query.order_by(Plan.sort_order, Plan.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def update_plan(
        self,
        plan_id: UUID,
        name: str | None = None,
        description: str | None = None,
        features: dict[str, Any] | None = None,
        limits: dict[str, Any] | None = None,
        trial_days: int | None = None,
        is_public: bool | None = None,
        sort_order: int | None = None,
        status: str | None = None,
    ) -> Plan:
        """Update a plan (creates new version)."""
        plan = self.get_plan(plan_id)
        if not plan:
            raise AppError(
                status=404,
                code="plan_not_found",
                title="Plan not found",
                detail="Plan not found",
            )

        # Create new version
        plan.version += 1

        if name is not None:
            plan.name = name
        if description is not None:
            plan.description = description
        if features is not None:
            plan.features = features
        if limits is not None:
            plan.limits = limits
        if trial_days is not None:
            if trial_days < 0:
                raise AppError(
                    status=400,
                    code="invalid_trial_days",
                    title="Invalid trial days",
                    detail="Trial days cannot be negative",
                )
            plan.trial_days = trial_days
        if is_public is not None:
            plan.is_public = is_public
        if sort_order is not None:
            plan.sort_order = sort_order
        if status is not None:
            if status not in ("draft", "active", "inactive", "archived"):
                raise AppError(
                    status=400,
                    code="invalid_status",
                    title="Invalid status",
                    detail="Status must be one of: draft, active, inactive, archived",
                )
            plan.status = status

        plan.updated_at = datetime.now(UTC)
        self._session.flush()
        return plan

    def activate_plan(self, plan_id: UUID) -> Plan:
        """Activate a plan."""
        return self.update_plan(plan_id, status="active")

    def archive_plan(self, plan_id: UUID) -> Plan:
        """Archive a plan."""
        return self.update_plan(plan_id, status="archived")

    def add_plan_feature(
        self,
        plan_id: UUID,
        feature_key: str,
        name: str,
        description: str | None = None,
        included: bool = True,
        limit_value: int | None = None,
        limit_unit: str | None = None,
        sort_order: int = 0,
    ) -> PlanFeature:
        """Add a feature to a plan."""
        plan = self.get_plan(plan_id)
        if not plan:
            raise AppError(
                status=404,
                code="plan_not_found",
                title="Plan not found",
                detail="Plan not found",
            )

        feature = PlanFeature(
            id=new_id(),
            plan_id=plan_id,
            feature_key=feature_key,
            name=name,
            description=description,
            included=True,
            limit_value=limit_value,
            limit_unit=limit_unit,
            sort_order=sort_order,
        )

        self._session.add(feature)
        self._session.flush()
        return feature

    def add_plan_limit(
        self,
        plan_id: UUID,
        limit_key: str,
        name: str,
        description: str | None = None,
        limit_value: int | None = None,
        limit_unit: str | None = None,
        soft_limit: int | None = None,
        hard_limit: int | None = None,
        overage_enabled: bool = True,
        overage_price: Decimal | None = None,
        overage_unit: str | None = None,
    ) -> PlanLimit:
        """Add a limit to a plan."""
        plan = self.get_plan(plan_id)
        if not plan:
            raise AppError(
                status=404,
                code="plan_not_found",
                title="Plan not found",
                detail="Plan not found",
            )

        limit = PlanLimit(
            id=new_id(),
            plan_id=plan_id,
            limit_key=limit_key,
            name=name,
            description=description,
            limit_value=limit_value,
            limit_unit=limit_unit,
            soft_limit=soft_limit,
            hard_limit=hard_limit,
            overage_enabled=overage_enabled,
            overage_price=overage_price,
            overage_unit=overage_unit,
        )

        self._session.add(limit)
        self._session.flush()
        return limit

    def get_plan_features(self, plan_id: UUID) -> list[PlanFeature]:
        """Get all features for a plan."""
        return list(
            self._session.scalars(
                select(PlanFeature)
                .where(PlanFeature.plan_id == plan_id)
                .order_by(PlanFeature.sort_order)
            ).all()
        )

    def get_plan_limits(self, plan_id: UUID) -> list[PlanLimit]:
        """Get all limits for a plan."""
        return list(
            self._session.scalars(select(PlanLimit).where(PlanLimit.plan_id == plan_id)).all()
        )


class PricingService:
    """Pricing and price version management service."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # =========================================================================
    # PRICES
    # =========================================================================

    def create_price(
        self,
        plan_id: UUID,
        currency: str,
        amount: Decimal,
        billing_interval: str,
        interval_count: int = 1,
        type: str = "recurring",
        billing_scheme: str = "per_unit",
        tiers: list[dict[str, Any]] | None = None,
        usage_type: str | None = None,
        usage_unit: str | None = None,
        included_units: int | None = None,
        overage_price: Decimal | None = None,
        tax_behavior: str = "exclusive",
        tax_code: str | None = None,
        effective_from: datetime | None = None,
        effective_to: datetime | None = None,
        created_by: UUID | None = None,
    ) -> Price:
        """Create a new price for a plan."""
        plan = self._session.get(Plan, plan_id)
        if not plan:
            raise AppError(
                status=404,
                code="plan_not_found",
                title="Plan not found",
                detail="Plan not found",
            )

        # Validate currency
        if not currency.isupper() or len(currency) != 3:
            raise AppError(
                status=400,
                code="invalid_currency",
                title="Invalid currency",
                detail="Currency must be 3-letter ISO 4217 code",
            )

        if amount < 0:
            raise AppError(
                status=400,
                code="invalid_amount",
                title="Invalid amount",
                detail="Amount cannot be negative",
            )

        if billing_interval not in ("day", "week", "month", "year"):
            raise AppError(
                status=400,
                code="invalid_billing_interval",
                title="Invalid billing interval",
                detail="Billing interval must be one of: day, week, month, year",
            )

        if interval_count <= 0:
            raise AppError(
                status=400,
                code="invalid_interval_count",
                title="Invalid interval count",
                detail="Interval count must be positive",
            )

        if type not in ("recurring", "usage", "one_time", "custom"):
            raise AppError(
                status=400,
                code="invalid_price_type",
                title="Invalid price type",
                detail="Type must be one of: recurring, usage, one_time, custom",
            )

        if billing_scheme not in (
            "per_unit",
            "per_seat",
            "tiered",
            "volume",
            "graduated",
            "flat",
            "custom",
        ):
            raise AppError(
                status=400,
                code="invalid_billing_scheme",
                title="Invalid billing scheme",
                detail=(
                    "Billing scheme must be one of: per_unit, "
                    "per_seat, tiered, volume, graduated, flat, "
                    "custom"
                ),
            )

        if tax_behavior not in ("exclusive", "inclusive", "unspecified"):
            raise AppError(
                status=400,
                code="invalid_tax_behavior",
                title="Invalid tax behavior",
                detail="Tax behavior must be one of: exclusive, inclusive, unspecified",
            )

        # Validate tiers for tiered/volume/graduated pricing
        if billing_scheme in ("tiered", "volume", "graduated"):
            if not tiers:
                raise AppError(
                    status=400,
                    code="tiers_required",
                    title="Tiers required",
                    detail="Tiers are required for tiered/volume/graduated pricing",
                )
            for tier in tiers:
                if "unit_price" not in tier:
                    raise AppError(
                        status=400,
                        code="tier_missing_price",
                        title="Tier missing price",
                        detail="Each tier must have a unit_price",
                    )

        # Validate usage pricing
        if type == "usage":
            if not usage_type:
                raise AppError(
                    status=400,
                    code="usage_type_required",
                    title="Usage type required",
                    detail="Usage type must be specified for usage-based pricing",
                )
            if usage_type not in ("licensed", "metered"):
                raise AppError(
                    status=400,
                    code="invalid_usage_type",
                    title="Invalid usage type",
                    detail="Usage type must be licensed or metered",
                )

        price = Price(
            id=new_id(),
            plan_id=plan_id,
            currency=currency.upper(),
            amount=amount,
            billing_interval=billing_interval,
            interval_count=interval_count,
            type=type,
            billing_scheme=billing_scheme,
            tiers=tiers,
            usage_type=usage_type,
            usage_unit=usage_unit,
            included_units=included_units,
            overage_price=overage_price,
            tax_behavior=tax_behavior,
            tax_code=tax_code,
            effective_from=effective_from or datetime.now(UTC),
            effective_to=effective_to,
            version=1,
            status="active",
            created_by=created_by or UUID("00000000-0000-0000-0000-000000000000"),
        )

        self._session.add(price)
        self._session.flush()

        # Create initial version
        self._create_price_version(
            price, created_by or UUID("00000000-0000-0000-0000-000000000000")
        )

        return price

    def _create_price_version(self, price: Price, created_by: UUID) -> PriceVersion:
        """Create an immutable price version record."""
        version = PriceVersion(
            id=new_id(),
            price_id=price.id,
            version=price.version,
            currency=price.currency,
            amount=price.amount,
            billing_interval=price.billing_interval,
            interval_count=price.interval_count,
            type=price.type,
            billing_scheme=price.billing_scheme,
            tiers=price.tiers,
            usage_type=price.usage_type,
            usage_unit=price.usage_unit,
            included_units=price.included_units,
            overage_price=price.overage_price,
            tax_behavior=price.tax_behavior,
            tax_code=price.tax_code,
            effective_from=price.effective_from,
            effective_to=price.effective_to,
            created_by=price.created_by,
        )

        self._session.add(version)
        self._session.flush()
        return version

    def get_price(self, price_id: UUID) -> Price | None:
        """Get price by ID."""
        return self._session.get(Price, price_id)

    def get_price_by_key(
        self, plan_id: UUID, currency: str, billing_interval: str, status: str = "active"
    ) -> Price | None:
        """Get active price for a plan by currency and interval."""
        return self._session.scalar(
            select(Price)
            .where(
                Price.plan_id == plan_id,
                Price.currency == currency.upper(),
                Price.billing_interval == billing_interval,
                Price.status == status,
            )
            .order_by(Price.created_at.desc())
        )

    def list_prices(
        self,
        plan_id: UUID | None = None,
        currency: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Price]:
        """List prices with optional filters."""
        query = select(Price)

        if plan_id:
            query = query.where(Price.plan_id == plan_id)
        if currency:
            query = query.where(Price.currency == currency.upper())
        if status:
            query = query.where(Price.status == status)

        query = query.order_by(Price.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def update_price(
        self,
        price_id: UUID,
        amount: Decimal | None = None,
        currency: str | None = None,
        billing_interval: str | None = None,
        interval_count: int | None = None,
        billing_scheme: str | None = None,
        tiers: list[dict[str, Any]] | None = None,
        usage_type: str | None = None,
        usage_unit: str | None = None,
        included_units: int | None = None,
        overage_price: Decimal | None = None,
        tax_behavior: str | None = None,
        tax_code: str | None = None,
        effective_from: datetime | None = None,
        effective_to: datetime | None = None,
        status: str | None = None,
        created_by: UUID | None = None,
    ) -> Price:
        """Update a price (creates new version)."""
        price = self._session.get(Price, price_id)
        if not price:
            raise AppError(
                status=404,
                code="price_not_found",
                title="Price not found",
                detail="Price not found",
            )

        # Validate changes
        if currency is not None:
            if not currency.isupper() or len(currency) != 3:
                raise AppError(
                    status=400,
                    code="invalid_currency",
                    title="Invalid currency",
                    detail="Currency must be 3-letter ISO 4217 code",
                )
            price.currency = currency.upper()

        if amount is not None:
            if amount < 0:
                raise AppError(
                    status=400,
                    code="invalid_amount",
                    title="Invalid amount",
                    detail="Amount cannot be negative",
                )
            price.amount = amount

        if billing_interval is not None:
            if billing_interval not in ("day", "week", "month", "year"):
                raise AppError(
                    status=400,
                    code="invalid_billing_interval",
                    title="Invalid billing interval",
                    detail="Billing interval must be one of: day, week, month, year",
                )
            price.billing_interval = billing_interval

        if interval_count is not None:
            if interval_count <= 0:
                raise AppError(
                    status=400,
                    code="invalid_interval_count",
                    title="Invalid interval count",
                    detail="Interval count must be positive",
                )
            price.interval_count = interval_count

        if billing_scheme is not None:
            if billing_scheme not in (
                "per_unit",
                "per_seat",
                "tiered",
                "volume",
                "graduated",
                "flat",
                "custom",
            ):
                raise AppError(
                    status=400,
                    code="invalid_billing_scheme",
                    title="Invalid billing scheme",
                    detail=(
                        "Billing scheme must be one of: per_unit, "
                        "per_seat, tiered, volume, graduated, flat, "
                        "custom"
                    ),
                )
            price.billing_scheme = billing_scheme

        if tiers is not None:
            price.tiers = tiers

        if usage_type is not None:
            if usage_type not in ("licensed", "metered"):
                raise AppError(
                    status=400,
                    code="invalid_usage_type",
                    title="Invalid usage type",
                    detail="Usage type must be licensed or metered",
                )
            price.usage_type = usage_type

        if usage_unit is not None:
            price.usage_unit = usage_unit

        if included_units is not None:
            price.included_units = included_units

        if overage_price is not None:
            price.overage_price = overage_price

        if tax_behavior is not None:
            if tax_behavior not in ("exclusive", "inclusive", "unspecified"):
                raise AppError(
                    status=400,
                    code="invalid_tax_behavior",
                    title="Invalid tax behavior",
                    detail="Tax behavior must be exclusive, inclusive, or unspecified",
                )
            price.tax_behavior = tax_behavior

        if tax_code is not None:
            price.tax_code = tax_code

        if effective_from is not None:
            price.effective_from = effective_from

        if effective_to is not None:
            price.effective_to = effective_to

        if status is not None:
            if status not in ("draft", "active", "inactive", "archived"):
                raise AppError(
                    status=400,
                    code="invalid_status",
                    title="Invalid status",
                    detail="Status must be one of: draft, active, inactive, archived",
                )
            price.status = status

        # Increment version and create version record
        price.version += 1
        price.updated_at = datetime.now(UTC)
        self._create_price_version(price, UUID("00000000-0000-0000-0000-000000000000"))

        self._session.flush()
        return price

    def get_price_versions(self, price_id: UUID) -> list[PriceVersion]:
        """Get all versions of a price."""
        return list(
            self._session.scalars(
                select(PriceVersion)
                .where(PriceVersion.price_id == price_id)
                .order_by(PriceVersion.version.desc())
            ).all()
        )

    def get_price_version(self, price_id: UUID, version: int) -> PriceVersion | None:
        """Get a specific price version."""
        return self._session.scalar(
            select(PriceVersion).where(
                PriceVersion.price_id == price_id,
                PriceVersion.version == version,
            )
        )

    def activate_price(self, price_id: UUID) -> Price:
        """Activate a price."""
        price = self._session.get(Price, price_id)
        if not price:
            raise AppError(
                status=404,
                code="price_not_found",
                title="Price not found",
                detail="Price not found",
            )

        price.status = "active"
        price.updated_at = datetime.now(UTC)
        self._session.flush()
        return price

    def archive_price(self, price_id: UUID) -> Price:
        """Archive a price."""
        price = self._session.get(Price, price_id)
        if not price:
            raise AppError(
                status=404,
                code="price_not_found",
                title="Price not found",
                detail="Price not found",
            )

        price.status = "archived"
        price.updated_at = datetime.now(UTC)
        self._session.flush()
        return price

    def create_price_tiers(
        self,
        price_id: UUID,
        tiers: list[dict[str, Any]],
    ) -> list[PriceTier]:
        """Create or replace tier definitions for a price."""
        price = self._session.get(Price, price_id)
        if not price:
            raise AppError(
                status=404,
                code="price_not_found",
                title="Price not found",
                detail="Price not found",
            )

        if price.billing_scheme not in ("tiered", "volume", "graduated"):
            raise AppError(
                status=400,
                code="invalid_billing_scheme_for_tiers",
                title="Invalid billing scheme",
                detail="Tiers are only supported for tiered, volume, or graduated pricing",
            )

        # Delete existing tiers
        self._session.execute(sa.delete(PriceTier).where(PriceTier.price_id == price_id))

        # Create new tiers
        tiers_created = []
        for i, tier_data in enumerate(tiers):
            tier = PriceTier(
                id=new_id(),
                price_id=price_id,
                up_to=tier_data.get("up_to"),
                unit_price=tier_data["unit_price"],
                sort_order=tier_data.get("sort_order", i),
            )
            self._session.add(tier)
            tiers_created.append(tier)

        self._session.flush()
        return tiers_created

    def get_price_tiers(self, price_id: UUID) -> list[PriceTier]:
        """Get all tiers for a price."""
        return list(
            self._session.scalars(
                select(PriceTier)
                .where(PriceTier.price_id == price_id)
                .order_by(PriceTier.sort_order)
            ).all()
        )


def get_product_service(session: Session) -> ProductService:
    """Dependency injection for ProductService."""
    return ProductService(session)


def get_pricing_service(session: Session) -> PricingService:
    """Dependency injection for PricingService."""
    return PricingService(session)
