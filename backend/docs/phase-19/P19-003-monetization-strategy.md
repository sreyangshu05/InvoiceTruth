# P19-003 — SaaS Monetization Strategy & Plan Architecture

**Date:** December 17, 2026  
**Phase:** 19 - Billing & Subscription Management  
**Prompt:** P19-003

---

## 1. Commercial Plan Architecture

### 1.1 Plan Hierarchy

```
INVOICETRUTH PRODUCT PORTFOLIO
│
├── INVOICETRUTH CORE (SaaS Platform)
│   ├── FREE PLAN
│   │   ├── Cost: ₹0/month
│   │   ├── Target: Evaluation, micro businesses
│   │   ├── Limits: 50 docs/month, 100 OCR pages, 1 seat, 1 GB storage
│   │   └── Features: Basic upload, manual review, 1 integration
│   │
│   ├── STARTER PLAN
│   │   ├── Cost: ₹2,499/month (₹24,990/year - 17% off)
│   │   ├── Target: Small businesses, freelancers
│   │   ├── Limits: 500 docs/month, 2,000 OCR pages, 3 seats, 10 GB storage
│   │   ├── Features: Auto-classification, 3 integrations, email support
│   │   └── Overage: ₹5/doc, ₹2/OCR page, ₹500/seat, ₹100/GB
│   │
│   ├── PROFESSIONAL PLAN
│   │   ├── Cost: ₹7,999/month (₹79,990/year - 17% off)
│   │   ├── Target: Growing businesses, accounting firms
│   │   ├── Limits: 5,000 docs/month, 25,000 OCR pages, 10 seats, 100 GB storage
│   │   ├── Features: Advanced classification, 10 integrations, API access, priority support
│   │   └── Overage: ₹3/doc, ₹1/OCR page, ₹400/seat, ₹50/GB
│   │
│   ├── BUSINESS PLAN
│   │   ├── Cost: ₹19,999/month (₹199,990/year - 17% off)
│   │   ├── Target: Mid-market, enterprises
│   │   ├── Limits: 25,000 docs/month, 100,000 OCR pages, 50 seats, 500 GB storage
│   │   ├── Features: Custom workflows, 25 integrations, SSO, dedicated support, SLA
│   │   └── Overage: ₹2/doc, ₹0.50/OCR page, ₹300/seat, ₹30/GB
│   │
│   └── ENTERPRISE PLAN
│       ├── Cost: Custom negotiated
│       ├── Target: Large enterprises, regulated industries
│       ├── Limits: Custom (unlimited available)
│       ├── Features: 
│       │   ├── Unlimited documents, OCR, seats, storage
│       │   ├── Custom integrations, on-premise option
│       │   ├── Dedicated infrastructure, compliance certifications
│       │   ├── Professional services, training, 24/7 support
│       │   └── Volume discounts, custom contracts
│       └── Pricing: Custom (minimum ₹50,000/month)
│
├── ADD-ON MODULES (can be added to any paid plan)
│   ├── ADVANCED OCR PACK
│   │   ├── Cost: ₹4,999/month
│   │   ├── Adds: 50,000 OCR pages, handwriting recognition, table extraction
│   │   └── Available on: Professional, Business, Enterprise
│   │
│   ├── ADVANCED ANALYTICS
│   │   ├── Cost: ₹7,999/month
│   │   ├── Adds: Custom dashboards, predictive insights, data export, API access
│   │   └── Available on: Business, Enterprise
│   │
│   ├── COMPLIANCE PACK
│   │   ├── Cost: ₹12,999/month
│   │   ├── Adds: Audit trails, data residency, retention policies, compliance reports
│   │   └── Available on: Business, Enterprise
│   │
│   └── PREMIUM SUPPORT
│       ├── Cost: ₹15,000/month
│       ├── Adds: 24/7 phone support, dedicated CSM, <1hr response, quarterly reviews
│       └── Available on: Professional, Business, Enterprise
```

### 1.2 Plan Comparison Matrix

| Feature | Free | Starter | Professional | Business | Enterprise |
|---------|------|---------|--------------|----------|------------|
| **Monthly Price (INR)** | 0 | 2,499 | 7,999 | 19,999 | Custom |
| **Annual Price (INR)** | 0 | 24,990 | 79,990 | 199,990 | Custom |
| **Documents/Month** | 50 | 500 | 5,000 | 25,000 | Unlimited |
| **OCR Pages/Month** | 100 | 2,000 | 25,000 | 100,000 | Unlimited |
| **Seats Included** | 1 | 3 | 10 | 50 | Unlimited |
| **Storage (GB)** | 1 | 10 | 100 | 500 | Unlimited |
| **Integrations** | 1 | 3 | 10 | 25 | Unlimited |
| **API Access** | ❌ | ❌ | ✅ | ✅ | ✅ |
| **SSO/SAML** | ❌ | ❌ | ❌ | ✅ | ✅ |
| **Custom Workflows** | ❌ | ❌ | ❌ | ✅ | ✅ |
| **SLA** | ❌ | ❌ | 99.5% | 99.9% | 99.99% |
| **Support** | Community | Email | Priority | Dedicated | 24/7 Phone |
| **Data Residency** | ❌ | ❌ | ❌ | India/US/EU | Custom |
| **Compliance Reports** | ❌ | ❌ | Basic | Advanced | Full |

### 1.3 Plan Versioning Strategy

```
PLAN VERSIONING MODEL
│
├── Plan v1 (Original Launch)
│   ├── Features: {ocr: 1000, api: 10000, seats: 10}
│   ├── Prices: Monthly ₹7,999, Annual ₹79,990
│   └── Status: ARCHIVED
│
├── Plan v2 (Q2 2026 - Feature Expansion)
│   ├── Features: {ocr: 25000, api: 50000, seats: 10, workflows: true}
│   ├── Prices: Monthly ₹7,999, Annual ₹79,990 (same price, more value)
│   └── Status: ACTIVE
│
├── Plan v3 (Q4 2026 - Price Adjustment)
│   ├── Features: {ocr: 25000, api: 100000, seats: 10, workflows: true, analytics: true}
│   ├── Prices: Monthly ₹8,999, Annual ₹89,990
│   └── Status: DRAFT (planned)
│
└── Migration Strategy
    ├── Existing subscriptions: Locked to Plan v2 price version
    ├── New subscriptions: Created on Plan v2 (current active)
    ├── Upgrade path: Plan v2 → Plan v3 (prorated)
    └── Downgrade path: Not allowed to archived versions
```

---

## 2. Pricing Architecture

### 2.1 Pricing Model Definitions

```python
class PricingModel:
    """Supported pricing models"""
    
    FLAT_RECURRING = "flat_recurring"      # Fixed amount per period
    PER_SEAT = "per_seat"                  # Price × quantity (seats)
    USAGE_BASED = "usage_based"            # Pay per unit consumed
    TIERED = "tiered"                      # Tiered pricing (first X units at price A, next Y at price B)
    VOLUME = "volume"                      # Volume discount (all units at lowest applicable tier)
    GRADUATED = "graduated"                # Progressive pricing (first X at A, next Y at B, etc.)
    HYBRID = "hybrid"                      # Base subscription + usage overage
    CUSTOM = "custom"                      # Enterprise negotiated
```

### 2.2 Price Structure

```python
class PriceStructure:
    """
    Complete price definition supporting all models
    """
    # Core
    currency: str                    # ISO 4217 (INR, USD, EUR, GBP)
    amount: Decimal(19,4)            # Base amount
    
    # Billing cadence
    billing_interval: Enum(month, year, week, day)
    interval_count: int              # Usually 1
    
    # Pricing model
    type: Enum(recurring, usage, one_time)
    billing_scheme: Enum(
        per_unit,           # Simple per-unit
        per_seat,           # Per seat/license
        tiered,             # Tiered pricing
        volume,             # Volume discount
        graduated,          # Graduated pricing
        flat                # Flat fee
    )
    
    # Tiered/Volume/Graduated pricing
    tiers: List[Tier] | None
    
    class Tier:
        up_to: int | None          # None = unlimited
        unit_price: Decimal(19,4)  # Price per unit in this tier
    
    # Usage-based pricing
    usage_type: Enum(licensed, metered)
    usage_unit: str | None         # "seat", "page", "api_call", "gb", "document"
    included_units: int | None     # Units included in base price
    overage_price: Decimal | None  # Price per unit over included
    
    # Tax
    tax_behavior: Enum(exclusive, inclusive, unspecified)
    tax_code: str | None
    
    # Validity
    effective_from: DateTime
    effective_to: DateTime | None
    version: int
```

### 2.3 Price Calculation Engine

```python
class PriceCalculator:
    """Deterministic price calculation for all models"""
    
    @staticmethod
    def calculate_recurring(price: Price, quantity: int = 1) -> Decimal:
        """Calculate recurring charge for subscription"""
        if price.billing_scheme == "per_seat":
            return price.amount * quantity
        elif price.billing_scheme == "flat":
            return price.amount
        else:
            # Per unit
            return price.amount * quantity
    
    @staticmethod
    def calculate_tiered(tiers: List[Tier], quantity: int) -> Decimal:
        """Tiered pricing: first N units at tier 1 price, next N at tier 2, etc."""
        total = Decimal(0)
        remaining = quantity
        
        for tier in sorted(tiers, key=lambda t: t.up_to or float('inf')):
            tier_limit = tier.up_to or float('inf')
            units_in_tier = min(remaining, tier_limit)
            total += units_in_tier * tier.unit_price
            remaining -= units_in_tier
            if remaining <= 0:
                break
        
        return total
    
    @staticmethod
    def calculate_volume(tiers: List[Tier], quantity: int) -> Decimal:
        """Volume pricing: all units at the lowest applicable tier price"""
        applicable_tier = None
        for tier in sorted(tiers, key=lambda t: t.up_to or float('inf')):
            if tier.up_to is None or quantity <= tier.up_to:
                applicable_tier = tier
                break
        
        if applicable_tier:
            return applicable_tier.unit_price * quantity
        return Decimal(0)
    
    @staticmethod
    def calculate_graduated(tiers: List[Tier], quantity: int) -> Decimal:
        """Graduated pricing: each tier applies to its range"""
        # Same as tiered for calculation
        return PriceCalculator.calculate_tiered(tiers, quantity)
    
    @staticmethod
    def calculate_usage(
        price: Price, 
        usage_quantity: Decimal, 
        included_units: int = 0
    ) -> dict:
        """Usage-based calculation with included units"""
        billable = max(Decimal(0), usage_quantity - included_units)
        
        if price.billing_scheme == "tiered":
            usage_amount = PriceCalculator.calculate_tiered(price.tiers, billable)
        elif price.billing_scheme == "volume":
            usage_amount = PriceCalculator.calculate_volume(price.tiers, billable)
        elif price.billing_scheme == "graduated":
            usage_amount = PriceCalculator.calculate_graduated(price.tiers, billable)
        else:
            overage_price = price.overage_price or price.amount
            usage_amount = billable * overage_price
        
        base_amount = price.amount  # Base subscription fee
        
        return {
            "base_amount": base_amount,
            "usage_amount": usage_amount,
            "total_amount": base_amount + usage_amount,
            "included_units_used": min(usage_quantity, included_units),
            "overage_units": billable
        }
```

### 2.4 Pricing Calculation Examples

```python
# Example 1: Per-seat pricing (Professional Plan)
price = Price(
    amount=Decimal("7999.00"),
    currency="INR",
    billing_scheme="per_seat",
    billing_interval="month",
    interval_count=1
)
# 10 seats = ₹79,990/month

# Example 2: Tiered usage (OCR pages)
price = Price(
    amount=Decimal("7999.00"),  # Base fee
    currency="INR",
    billing_scheme="tiered",
    billing_interval="month",
    tiers=[
        Tier(up_to=10000, unit_price=Decimal("1.00")),    # First 10K pages: ₹1/page
        Tier(up_to=50000, unit_price=Decimal("0.75")),    # Next 40K: ₹0.75/page
        Tier(up_to=None, unit_price=Decimal("0.50")),     # Beyond 50K: ₹0.50/page
    ],
    included_units=25000,  # 25K pages included in base
    overage_price=Decimal("0.50")
)

# Usage: 30,000 pages
# Base: ₹7,999
# Overage: 5,000 pages × tiered pricing
#   First 10K (of overage): 10,000 × ₹1.00 = ₹10,000 (but only 5,000 overage)
#   Actually: 5,000 × ₹1.00 = ₹5,000 (first tier covers all overage)
# Total: ₹12,999

# Example 3: Hybrid (Base + Usage overage)
price = Price(
    amount=Decimal("19999.00"),  # Business plan base
    currency="INR",
    billing_scheme="per_unit",
    included_units=100000,  # 100K docs included
    overage_price=Decimal("2.00")  # ₹2/doc overage
)
# 120,000 documents = ₹19,999 + 20,000 × ₹2 = ₹59,999
```

---

## 3. Plan Configuration System

### 3.1 Plan Configuration Schema

```yaml
# config/plans.yaml
plans:
  free:
    id: "plan_free"
    name: "Free"
    product_id: "invoicetruth_core"
    interval: "month"
    interval_count: 1
    trial_days: 0
    version: 1
    is_public: true
    sort_order: 0
    features:
      documents_per_month: 50
      ocr_pages_per_month: 100
      api_calls_per_month: 1000
      storage_gb: 1
      max_seats: 1
      integrations: 1
      api_access: false
      sso: false
      custom_workflows: false
      analytics: "none"
      support_level: "community"
      sla_percentage: 0
    limits:
      documents_per_month: 50
      ocr_pages_per_month: 100
      api_calls_per_month: 1000
      storage_gb: 1
      max_seats: 1
      integrations: 1
    prices:
      - currency: "INR"
        amount: 0
        billing_interval: "month"
        interval_count: 1
        type: "recurring"
        billing_scheme: "flat"
        tax_behavior: "exclusive"
    status: "active"
    sort_order: 0

  starter:
    id: "plan_starter"
    name: "Starter"
    product_id: "invoicetruth_core"
    interval: "month"
    interval_count: 1
    trial_days: 14
    version: 1
    is_public: true
    sort_order: 1
    features:
      documents_per_month: 500
      ocr_pages_per_month: 2000
      api_calls_per_month: 50000
      storage_gb: 10
      max_seats: 3
      integrations: 3
      api_access: false
      sso: false
      custom_workflows: false
      analytics: "basic"
      support_level: "email"
      sla_percentage: 99.5
    limits:
      documents_per_month: 500
      ocr_pages_per_month: 2000
      api_calls_per_month: 50000
      storage_gb: 10
      max_seats: 3
      integrations: 3
    prices:
      - currency: "INR"
        amount: 2499.00
        billing_interval: "month"
        interval_count: 1
        type: "recurring"
        billing_scheme: "per_seat"
        tax_behavior: "exclusive"
      - currency: "INR"
        amount: 24990.00
        billing_interval: "year"
        interval_count: 1
        type: "recurring"
        billing_scheme: "per_seat"
        tax_behavior: "exclusive"
    status: "active"
    sort_order: 1

  professional:
    id: "plan_professional"
    name: "Professional"
    product_id: "invoicetruth_core"
    interval: "month"
    interval_count: 1
    trial_days: 14
    version: 2
    is_public: true
    sort_order: 2
    features:
      documents_per_month: 5000
      ocr_pages_per_month: 25000
      api_calls_per_month: 200000
      storage_gb: 100
      max_seats: 10
      integrations: 10
      api_access: true
      sso: false
      custom_workflows: false
      analytics: "standard"
      support_level: "priority"
      sla_percentage: 99.9
    limits:
      documents_per_month: 5000
      ocr_pages_per_month: 25000
      api_calls_per_month: 200000
      storage_gb: 100
      max_seats: 10
      integrations: 10
    prices:
      - currency: "INR"
        amount: 7999.00
        billing_interval: "month"
        interval_count: 1
        type: "recurring"
        billing_scheme: "per_seat"
        tax_behavior: "exclusive"
      - currency: "INR"
        amount: 79990.00
        billing_interval: "year"
        interval_count: 1
        type: "recurring"
        billing_scheme: "per_seat"
        tax_behavior: "exclusive"
    status: "active"
    sort_order: 2

  business:
    id: "plan_business"
    name: "Business"
    product_id: "invoicetruth_core"
    interval: "month"
    interval_count: 1
    trial_days: 30
    version: 1
    is_public: true
    sort_order: 3
    features:
      documents_per_month: 25000
      ocr_pages_per_month: 100000
      api_calls_per_month: 1000000
      storage_gb: 500
      max_seats: 50
      integrations: 25
      api_access: true
      sso: true
      custom_workflows: true
      analytics: "advanced"
      support_level: "dedicated"
      sla_percentage: 99.95
    limits:
      documents_per_month: 25000
      ocr_pages_per_month: 100000
      api_calls_per_month: 1000000
      storage_gb: 500
      max_seats: 50
      integrations: 25
    prices:
      - currency: "INR"
        amount: 19999.00
        billing_interval: "month"
        interval_count: 1
        type: "recurring"
        billing_scheme: "per_seat"
        tax_behavior: "exclusive"
      - currency: "INR"
        amount: 199990.00
        billing_interval: "year"
        interval_count: 1
        type: "recurring"
        billing_scheme: "per_seat"
        tax_behavior: "exclusive"
    status: "active"
    sort_order: 3

  enterprise:
    id: "plan_enterprise"
    name: "Enterprise"
    product_id: "invoicetruth_core"
    interval: "month"
    interval_count: 1
    trial_days: 60
    version: 1
    is_public: false
    sort_order: 4
    features:
      documents_per_month: -1
      ocr_pages_per_month: -1
      api_calls_per_month: -1
      storage_gb: -1
      max_seats: -1
      integrations: -1
      api_access: true
      sso: true
      custom_workflows: true
      analytics: "premium"
      support_level: "premium"
      sla_percentage: 99.99
    limits:
      documents_per_month: -1
      ocr_pages_per_month: -1
      api_calls_per_month: -1
      storage_gb: -1
      max_seats: -1
      integrations: -1
    prices:
      - currency: "INR"
        amount: 50000.00  # Minimum
        billing_interval: "month"
        interval_count: 1
        type: "custom"
        billing_scheme: "custom"
        tax_behavior: "exclusive"
    status: "active"
    sort_order: 4

addons:
  advanced_ocr:
    id: "addon_advanced_ocr"
    name: "Advanced OCR Pack"
    description: "50K OCR pages, handwriting recognition, table extraction"
    compatible_plans: ["professional", "business", "enterprise"]
    prices:
      - currency: "INR"
        amount: 4999.00
        billing_interval: "month"
        type: "recurring"
        billing_scheme: "flat"
    
  advanced_analytics:
    id: "addon_advanced_analytics"
    name: "Advanced Analytics"
    description: "Custom dashboards, predictive insights, data export, API access"
    compatible_plans: ["business", "enterprise"]
    prices:
      - currency: "INR"
        amount: 7999.00
        billing_interval: "month"
        type: "recurring"
        billing_scheme: "flat"
    
  compliance_pack:
    id: "addon_compliance"
    name: "Compliance Pack"
    description: "Audit trails, data residency, retention policies, compliance reports"
    compatible_plans: ["business", "enterprise"]
    prices:
      - currency: "INR"
        amount: 12999.00
        billing_interval: "month"
        type: "recurring"
        billing_scheme: "flat"
    
  premium_support:
    id: "addon_premium_support"
    name: "Premium Support"
    description: "24/7 phone support, dedicated CSM, <1hr response, quarterly reviews"
    compatible_plans: ["professional", "business", "enterprise"]
    prices:
      - currency: "INR"
        amount: 15000.00
        billing_interval: "month"
        type: "recurring"
        billing_scheme: "flat"
```

---

## 4. Commercial Rules Engine

### 4.1 Pricing Rules

```python
class PricingRulesEngine:
    """Configurable commercial rules"""
    
    # Trial Rules
    TRIAL_RULES = {
        "free_trial_eligibility": "one_per_organization",
        "trial_requires_payment_method": True,
        "trial_extension_requires_approval": True,
        "max_trial_extensions": 1,
        "max_trial_extension_days": 30,
    }
    
    # Upgrade/Downgrade Rules
    UPGRADE_DOWNGRADE_RULES = {
        "upgrade": {
            "effective": "immediate",           # Immediate or scheduled
            "proration": "charge",              # "charge", "credit", "none"
            "payment_required": True,           # Immediate payment for upgrade
        },
        "downgrade": {
            "effective": "end_of_period",       # Immediate or end_of_period
            "proration": "credit",              # Credit for unused portion
            "allow_immediate": False,           # Can customer force immediate?
        },
        "seat_change": {
            "effective": "immediate",
            "proration": "charge_or_credit",
        }
    }
    
    # Cancellation Rules
    CANCELLATION_RULES = {
        "immediate_cancellation": {
            "allowed": True,
            "refund_policy": "unused_full_months",  # Refund unused full months
            "data_retention_days": 90,
        },
        "end_of_period_cancellation": {
            "allowed": True,
            "access_until": "period_end",
        },
        "trial_cancellation": {
            "allowed": True,
            "immediate": True,
            "data_retention_days": 30,
        }
    }
    
    # Trial Abuse Prevention
    TRIAL_ABUSE_PREVENTION = {
        "max_trials_per_organization": 1,
        "max_trials_per_user": 1,
        "require_payment_method_for_trial": True,
        "block_disposable_emails": True,
        "track_by": ["organization_domain", "user_email", "ip_address"],
    }
    
    # Seat Management
    SEAT_RULES = {
        "minimum_seats": 1,
        "maximum_seats_by_plan": {
            "free": 1,
            "starter": 10,
            "professional": 50,
            "business": 200,
            "enterprise": 10000,
        },
        "seat_increase": {
            "effective": "immediate",
            "proration": "charge",
        },
        "seat_decrease": {
            "effective": "end_of_period",
            "proration": "credit",
            "minimum_notice_days": 0,
        }
    }
    
    # Usage Overage Rules
    OVERAGE_RULES = {
        "soft_limit_percentage": 80,    # Warning at 80%
        "hard_limit_percentage": 100,   # Block at 100%
        "allow_overage_by_default": True,
        "overage_notification_frequency": "daily",
        "auto_upgrade_suggestion": True,
    }
    
    # Dunning Rules
    DUNNING_RULES = {
        "grace_period_days": 7,
        "retry_schedule": [
            {"day": 1, "action": "retry_payment", "notify": True},
            {"day": 3, "action": "retry_payment", "notify": True},
            {"day": 7, "action": "retry_payment", "notify": True},
            {"day": 14, "action": "escalate", "notify": True, "escalate_to": "admin"},
        ],
        "max_retries": 3,
        "escalation_action": "suspend",
        "suspend_after_days": 21,
    }
```

### 4.2 Enterprise Override Rules

```python
class EnterpriseOverrideEngine:
    """Enterprise-specific commercial overrides"""
    
    OVERRIDEABLE_FIELDS = {
        "pricing": ["amount", "currency", "billing_interval", "overage_price"],
        "limits": ["documents", "ocr_pages", "api_calls", "storage_gb", "seats", "integrations"],
        "features": ["api_access", "sso", "custom_workflows", "analytics", "support_level", "sla"],
        "billing": ["billing_interval", "payment_terms", "payment_method", "invoice_frequency"],
        "support": ["support_level", "response_time", "dedicated_csm", "phone_support"],
        "compliance": ["data_residency", "certifications", "audit_logs", "retention"],
    }
    
    @classmethod
    def apply_overrides(cls, base_plan: Plan, overrides: dict) -> Plan:
        """Apply enterprise overrides to base plan"""
        plan = deepcopy(base_plan)
        
        for category, fields in cls.OVERRIDEABLE_FIELDS.items():
            if category in overrides:
                for field in fields:
                    if field in overrides[category]:
                        setattr(plan, field, overrides[category][field])
        
        # Recalculate price version
        plan.version += 1
        return plan
```

---

## 5. Currency & Localization

### 5.1 Supported Currencies

| Currency | Code | Symbol | Decimal Places | Regions |
|----------|------|--------|----------------|---------|
| Indian Rupee | INR | ₹ | 2 | India |
| US Dollar | USD | $ | 2 | USA, International |
| Euro | EUR | € | 2 | EU |
| British Pound | GBP | £ | 2 | UK |
| Singapore Dollar | SGD | S$ | 2 | Singapore |
| Australian Dollar | AUD | A$ | 2 | Australia |

### 5.2 Currency Handling Rules

```python
class CurrencyManager:
    """Currency handling with proper precision"""
    
    SUPPORTED_CURRENCIES = ["INR", "USD", "EUR", "GBP", "SGD", "AUD"]
    DECIMAL_PLACES = 2  # All supported currencies use 2 decimal places
    CALCULATION_PRECISION = 4  # Internal precision for calculations
    
    @classmethod
    def validate_currency(cls, currency: str) -> bool:
        return currency.upper() in cls.SUPPORTED_CURRENCIES
    
    @classmethod
    def format_amount(cls, amount: Decimal, currency: str) -> str:
        """Format amount with proper symbol and formatting"""
        symbols = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£", "SGD": "S$", "AUD": "A$"}
        symbol = symbols.get(currency, currency)
        formatted = f"{amount:,.2f}"
        return f"{symbol}{formatted}"
    
    @classmethod
    def convert(cls, amount: Decimal, from_currency: str, to_currency: str, rate: Decimal) -> Decimal:
        """Convert between currencies using provided rate"""
        if from_currency == to_currency:
            return amount.quantize(Decimal('0.01'))
        return (amount * rate).quantize(Decimal('0.01'))
```

### 5.3 Exchange Rate Handling

```yaml
# config/exchange_rates.yaml
exchange_rates:
  provider: "ecb"  # European Central Bank
  base_currency: "USD"
  update_schedule: "0 6 * * *"  # Daily at 6 AM UTC
  fallback_rates:
    INR: 83.12
    EUR: 0.92
    GBP: 0.79
    SGD: 1.34
    AUD: 1.52
  cache_ttl_hours: 24
```

---

## 6. Tax Architecture (India GST Focus)

### 6.1 GST Compliance

```python
class GSTCompliance:
    """India GST compliance engine"""
    
    # GST Rates (as of 2026)
    GST_RATES = {
        "software_services": Decimal("0.18"),      # 18% - standard
        "information_technology": Decimal("0.18"),  # 18%
        "cloud_services": Decimal("0.18"),          # 18%
        "exports": Decimal("0.00"),                 # Zero-rated
        "sez_supply": Decimal("0.00"),              # Zero-rated for SEZ
        "exempt": Decimal("0.00"),                  # Exempt
    }
    
    # HSN/SAC Codes
    HSN_CODES = {
        "software_license": "997331",       # Licensing services
        "saas_subscription": "998314",      # IT software services
        "ocr_processing": "998314",         # Data processing
        "document_management": "998314",    # IT services
        "api_access": "998314",             # IT services
    }
    
    @classmethod
    def determine_gst_type(cls, from_state: str, to_state: str, is_export: bool) -> str:
        """Determine GST type: CGST+SGST (intra) or IGST (inter/export)"""
        if is_export:
            return "export"
        if from_state == to_state:
            return "intra_state"
        return "inter_state"
    
    @classmethod
    def calculate_gst(cls, amount: Decimal, gst_type: str, rate: Decimal = None) -> dict:
        """Calculate GST breakdown"""
        rate = rate or cls.GST_RATES["software_services"]
        tax_amount = (amount * rate).quantize(Decimal('0.01'))
        
        if gst_type == "intra_state":
            cgst = (tax_amount / 2).quantize(Decimal('0.01'))
            sgst = (tax_amount - cgst).quantize(Decimal('0.01'))
            return {"cgst": cgst, "sgst": sgst, "igst": Decimal("0.00"), "total": tax_amount}
        elif gst_type == "inter_state":
            return {"cgst": Decimal("0.00"), "sgst": Decimal("0.00"), "igst": tax_amount, "total": tax_amount}
        else:  # export
            return {"cgst": Decimal("0.00"), "sgst": Decimal("0.00"), "igst": Decimal("0.00"), "total": Decimal("0.00")}
    
    @classmethod
    def validate_gstin(cls, gstin: str) -> bool:
        """Validate GSTIN format (15 chars: 2 state + 10 PAN + 1 entity + 1 Z + 1 checksum)"""
        import re
        pattern = r'^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$'
        if not re.match(pattern, gstin):
            return False
        # TODO: Implement checksum validation
        return True
```

### 6.2 Place of Supply Rules

```python
class PlaceOfSupply:
    """Determine place of supply for GST"""
    
    @classmethod
    def determine(cls, supplier_state: str, recipient_state: str, service_type: str) -> dict:
        """
        For B2B services: Location of recipient
        For B2C services: Location of service provider (usually)
        For exports: Location outside India
        """
        if service_type in ["exports", "sez"]:
            return {
                "place_of_supply": "outside_india",
                "gst_type": "export",
                "gst_rate": Decimal("0.00")
            }
        
        # B2B Services - Place of supply = Location of recipient
        if recipient_state:
            if recipient_state == "outside_india":
                return {"place_of_supply": "outside_india", "gst_type": "export"}
            return {
                "place_of_supply": recipient_state,
                "gst_type": "intra_state" if recipient_state == supplier_state else "inter_state"
            }
        
        # Default: Supplier location
        return {
            "place_of_supply": supplier_state,
            "gst_type": "intra_state" if supplier_state == recipient_state else "inter_state"
        }
```

---

## 6. Plan Migration & Upgrade Paths

```python
class PlanMigrationEngine:
    """Handles plan migrations and upgrades"""
    
    MIGRATION_PATHS = {
        "free": ["starter", "professional"],
        "starter": ["professional", "business"],
        "professional": ["business", "enterprise"],
        "business": ["enterprise"],
        "enterprise": [],  # Top tier
    }
    
    @classmethod
    def get_upgrade_path(cls, current_plan: str) -> list:
        return cls.MIGRATION_PATHS.get(current_plan, [])
    
    @classmethod
    def validate_upgrade(cls, current_plan: str, target_plan: str) -> bool:
        return target_plan in cls.MIGRATION_PATHS.get(current_plan, [])
    
    @classmethod
    def calculate_upgrade_cost(cls, current_subscription, target_plan, target_price) -> dict:
        """Calculate prorated upgrade cost"""
        # Implementation in P19-015
        pass
```

---

## 7. Summary: Complete Plan Architecture

| Layer | Component | Purpose |
|-------|-----------|---------|
| **Product Layer** | Product, Plan, PlanFeature, PlanLimit | Define what's sold |
| **Pricing Layer** | Price, PriceVersion, Tier, PricingRule | Define how much |
| **Subscription Layer** | Subscription, SubscriptionItem, History | Track who has what |
| **Billing Layer** | BillingAccount, Invoice, Payment, Ledger | Track money |
| **Usage Layer** | UsageEvent, UsageAggregate, Entitlement | Track consumption |
| **Commercial Layer** | Plan, Price, Rules, Migration | Define business rules |
| **Tax Layer** | TaxConfig, GSTCalculator, PlaceOfSupply | Compliance |
| **Currency Layer** | CurrencyManager, ExchangeRate | Multi-currency |
| **Analytics Layer** | RevenueSnapshot, MRRMovement | Business intelligence |

This architecture is:
- **Configurable**: Commercial changes without code changes
- **Auditable**: Full version history, immutable records
- **Extensible**: New pricing models, currencies, tax regimes
- **Compliant**: India GST ready, PCI aware
- **Scalable**: Decimal precision, tenant isolation, audit trails

---

*End of P19-003 SaaS Monetization Strategy & Plan Architecture*