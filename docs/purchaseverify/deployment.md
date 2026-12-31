# PurchaseVerify Deployment Guide

## Overview

Deployment instructions for the PurchaseVerify module (Phase 09) of InvoiceTruth.

---

## Prerequisites

### Infrastructure

| Component | Version | Notes |
|-----------|---------|-------|
| PostgreSQL | 15+ | With `uuid-ossp`, `pgcrypto`, `btree_gin` extensions |
| Redis | 7+ | For caching, session storage |
| Python | 3.11+ | Backend runtime |
| Node.js | 20+ | Frontend build |
| Kubernetes | 1.28+ | Orchestration (optional) |

### Database Extensions

```sql
-- Required extensions (run as superuser)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "btree_gin";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";  -- For fuzzy matching
```

---

## Database Migration

### Apply Migrations

```bash
cd backend
# Apply all pending migrations
alembic upgrade head

# Verify current revision
alembic current

# Expected: 0019_purchaseverify (head)
```

### Verify Migration

```bash
# Check tables created
psql -d invoicetruth -c "
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'public' 
AND table_name LIKE 'purchase%' 
   OR table_name LIKE 'supplier%' 
   OR table_name LIKE 'invoice%' 
   OR table_name LIKE 'goods%' 
   OR table_name LIKE 'verification%' 
   OR table_name LIKE 'discrepancy%' 
   OR table_name LIKE 'procurement%' 
   OR table_name LIKE 'three_way%'
ORDER BY table_name;
"

# Expected: 20 tables
```

### RLS Verification

```sql
-- Verify RLS enabled on all procurement tables
SELECT tablename, rowsecurity 
FROM pg_tables 
WHERE schemaname = 'public' 
AND (tablename LIKE 'purchase%' OR tablename LIKE 'supplier%' 
     OR tablename LIKE 'invoice%' OR tablename LIKE 'goods%' 
     OR tablename LIKE 'verification%' OR tablename LIKE 'discrepancy%' 
     OR tablename LIKE 'procurement%' OR tablename LIKE 'three_way%')
ORDER BY tablename;
```

---

## Backend Deployment

### Environment Variables

```bash
# Database
DATABASE_URL=postgresql+psycopg://user:pass@host:5432/invoicetruth
DATABASE_POOL_SIZE=20
DATABASE_MAX_OVERFLOW=10

# Redis
REDIS_URL=redis://localhost:6379/0

# Authentication
OIDC_ISSUER_URL=https://auth.example.com
OIDC_CLIENT_ID=invoicetruth
OIDC_CLIENT_SECRET=***
JWT_SECRET_KEY=***
JWT_ALGORITHM=RS256

# DocumentHub integration
DOCUMENTHUB_API_URL=http://documenthub:8000
DOCUMENTHUB_API_KEY=***

# TruthOCR integration
TRUTHOCR_API_URL=http://truthocr:8000
TRUTHOCR_API_KEY=***

# EntityLink integration
ENTITYLINK_API_URL=http://entitylink:8000
ENTITYLINK_API_KEY=***

# Procurement configuration
PROCUREMENT_AUTO_MATCH_THRESHOLD=0.95
PROCUREMENT_SUGGEST_MATCH_THRESHOLD=0.85
PROCUREMENT_QUANTITY_TOLERANCE_PCT=0.02
PROCUREMENT_PRICE_TOLERANCE_PCT=0.01
PROCUREMENT_TAX_TOLERANCE_PCT=0.005

# Feature flags
ENABLE_THREE_WAY_MATCHING=true
ENABLE_AUTO_VERIFICATION=true
ENABLE_DUPLICATE_DETECTION=true

# Monitoring
SENTRY_DSN=***
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel:4317
```

### Docker Build

```dockerfile
# backend/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY src/ ./src/
COPY alembic/ ./alembic/
COPY alembic.ini .

# Run migrations on startup
CMD ["sh", "-c", "alembic upgrade head && uvicorn invoicetruth.main:app --host 0.0.0.0 --port 8000"]
```

### Health Checks

```python
# backend/src/invoicetruth/health.py
@router.get("/health")
async def health_check(db: Session = Depends(get_db)):
    # Database connectivity
    db.execute(text("SELECT 1"))
    
    # Redis connectivity
    await redis.ping()
    
    # Migration status
    from alembic.command import current
    from alembic.config import Config
    cfg = Config("alembic.ini")
    current_rev = current(cfg)
    
    return {
        "status": "healthy",
        "database": "connected",
        "redis": "connected",
        "migration": current_rev,
        "version": "0.9.0"
    }

@router.get("/health/ready")
async def readiness_check():
    # Check dependent services
    checks = await asyncio.gather(
        check_documenthub(),
        check_truthocr(),
        check_entitylink(),
        return_exceptions=True
    )
    
    return {
        "ready": all(not isinstance(c, Exception) for c in checks),
        "dependencies": {
            "documenthub": "ok" if not isinstance(checks[0], Exception) else "failed",
            "truthocr": "ok" if not isinstance(checks[1], Exception) else "failed",
            "entitylink": "ok" if not isinstance(checks[2], Exception) else "failed",
        }
    }
```

---

## Frontend Deployment

### Build

```bash
cd apps/web
npm ci
npm run build
# Output in apps/web/dist/
```

### Environment Variables

```bash
# .env.production
VITE_API_URL=https://api.example.com/api/v1
VITE_WS_URL=wss://api.example.com/ws
VITE_TENANT_ID=***
VITE_FEATURE_PROCUREMENT=true
VITE_FEATURE_THREE_WAY_MATCHING=true
```

### Nginx Config

```nginx
server {
    listen 80;
    server_name procurement.example.com;
    root /var/www/procurement;
    index index.html;

    # SPA routing
    location / {
        try_files $uri $uri/ /index.html;
    }

    # API proxy
    location /api/ {
        proxy_pass http://backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebSocket
    location /ws/ {
        proxy_pass http://backend:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    # Static assets caching
    location /assets/ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

---

## Kubernetes Deployment

### Namespace

```yaml
# k8s/namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: invoicetruth-procurement
  labels:
    app: invoicetruth
    module: purchaseverify
```

### ConfigMap

```yaml
# k8s/configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: purchaseverify-config
  namespace: invoicetruth-procurement
data:
  PROCUREMENT_AUTO_MATCH_THRESHOLD: "0.95"
  PROCUREMENT_SUGGEST_MATCH_THRESHOLD: "0.85"
  PROCUREMENT_QUANTITY_TOLERANCE_PCT: "0.02"
  PROCUREMENT_PRICE_TOLERANCE_PCT: "0.01"
  PROCUREMENT_TAX_TOLERANCE_PCT: "0.005"
  ENABLE_THREE_WAY_MATCHING: "true"
  ENABLE_AUTO_VERIFICATION: "true"
```

### Secret

```yaml
# k8s/secret.yaml (apply with sealed-secrets or external-secrets)
apiVersion: v1
kind: Secret
metadata:
  name: purchaseverify-secrets
  namespace: invoicetruth-procurement
type: Opaque
stringData:
  DATABASE_URL: "postgresql+psycopg://..."
  REDIS_URL: "redis://..."
  OIDC_CLIENT_SECRET: "..."
  JWT_SECRET_KEY: "..."
  DOCUMENTHUB_API_KEY: "..."
  TRUTHOCR_API_KEY: "..."
  ENTITYLINK_API_KEY: "..."
```

### Backend Deployment

```yaml
# k8s/backend-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: purchaseverify-backend
  namespace: invoicetruth-procurement
spec:
  replicas: 3
  selector:
    matchLabels:
      app: purchaseverify-backend
  template:
    metadata:
      labels:
        app: purchaseverify-backend
    spec:
      containers:
      - name: backend
        image: invoicetruth/purchaseverify-backend:0.9.0
        ports:
        - containerPort: 8000
        envFrom:
        - configMapRef:
            name: purchaseverify-config
        - secretRef:
            name: purchaseverify-secrets
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "1Gi"
            cpu: "1000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health/ready
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 5
```

### Frontend Deployment

```yaml
# k8s/frontend-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: purchaseverify-frontend
  namespace: invoicetruth-procurement
spec:
  replicas: 2
  selector:
    matchLabels:
      app: purchaseverify-frontend
  template:
    metadata:
      labels:
        app: purchaseverify-frontend
    spec:
      containers:
      - name: frontend
        image: invoicetruth/purchaseverify-frontend:0.9.0
        ports:
        - containerPort: 80
        resources:
          requests:
            memory: "128Mi"
            cpu: "100m"
          limits:
            memory: "256Mi"
            cpu: "500m"
```

### Service & Ingress

```yaml
# k8s/service.yaml
apiVersion: v1
kind: Service
metadata:
  name: purchaseverify-backend
  namespace: invoicetruth-procurement
spec:
  selector:
    app: purchaseverify-backend
  ports:
  - port: 8000
    targetPort: 8000
---
apiVersion: v1
kind: Service
metadata:
  name: purchaseverify-frontend
  namespace: invoicetruth-procurement
spec:
  selector:
    app: purchaseverify-frontend
  ports:
  - port: 80
    targetPort: 80
---
# k8s/ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: purchaseverify-ingress
  namespace: invoicetruth-procurement
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/rate-limit: "100"
spec:
  tls:
  - hosts:
    - procurement.example.com
    secretName: purchaseverify-tls
  rules:
  - host: procurement.example.com
    http:
      paths:
      - path: /api
        pathType: Prefix
        backend:
          service:
            name: purchaseverify-backend
            port:
              number: 8000
      - path: /
        pathType: Prefix
        backend:
          service:
            name: purchaseverify-frontend
            port:
              number: 80
```

---

## Configuration Management

### Procurement Rules Configuration

```yaml
# ConfigMap for verification rules
apiVersion: v1
kind: ConfigMap
metadata:
  name: verification-rules
  namespace: invoicetruth-procurement
data:
  rules.yaml: |
    tolerances:
      quantity_tolerance_pct: 0.02
      price_tolerance_pct: 0.01
      tax_tolerance_pct: 0.005
      total_tolerance_pct: 0.005
    
    approval_thresholds:
      "0": 1
      "1000": 1
      "10000": 2
      "100000": 3
    
    matching:
      auto_match_threshold: 0.95
      suggest_match_threshold: 0.85
      fuzzy_match_threshold: 0.70
    
    behavior:
      allow_partial_invoicing: true
      allow_multiple_invoices_per_po: true
      require_receipt_for_payment: false
```

---

## Monitoring & Observability

### Prometheus Metrics

```python
# backend/src/invoicetruth/metrics.py
from prometheus_client import Counter, Histogram, Gauge

# Business metrics
procurement_po_created = Counter('procurement_po_created_total', 'POs created', ['status'])
procurement_invoice_uploaded = Counter('procurement_invoice_uploaded_total', 'Invoices uploaded')
procurement_invoice_matched = Counter('procurement_invoice_matched_total', 'Invoices matched', ['match_type'])
procurement_verification_findings = Counter('procurement_verification_findings_total', 'Findings generated', ['type', 'severity'])
procurement_discrepancies_resolved = Counter('procurement_discrepancies_resolved_total', 'Discrepancies resolved', ['resolution_type'])

# Performance
procurement_matching_duration = Histogram('procurement_matching_duration_seconds', 'Matching latency')
procurement_verification_duration = Histogram('procurement_verification_duration_seconds', 'Verification latency')

# System
procurement_active_pos = Gauge('procurement_active_pos', 'Active POs', ['status'])
procurement_open_findings = Gauge('procurement_open_findings', 'Open findings', ['severity'])
```

### Grafana Dashboard

Key panels:
- PO pipeline (draft → approved → sent → received → invoiced → closed)
- Invoice matching rate (auto vs manual)
- Verification findings by type/severity
- Discrepancy resolution time
- Three-way match success rate
- Duplicate detection rate

### Alerting Rules

```yaml
# prometheus/alerts.yaml
groups:
- name: procurement
  rules:
  - alert: HighManualReviewRate
    expr: rate(procurement_verification_findings_total[5m]) / rate(procurement_invoice_matched_total[5m]) > 0.3
    for: 15m
    labels:
      severity: warning
    annotations:
      summary: "High manual review rate for invoice verification"
  
  - alert: VerificationLatencyHigh
    expr: histogram_quantile(0.95, procurement_verification_duration_seconds_bucket) > 5
    for: 5m
    labels:
      severity: warning
    annotations:
      summary: "Verification engine latency above 5s p95"
  
  - alert: DuplicateInvoicesDetected
    expr: increase(procurement_verification_findings_total{finding_type="duplicate_invoice"}[1h]) > 5
    for: 1m
    labels:
      severity: critical
    annotations:
      summary: "Multiple duplicate invoices detected"
```

---

## Rollout Strategy

### Blue-Green Deployment

```bash
# 1. Deploy to green environment
kubectl apply -f k8s/ -n invoicetruth-procurement-green

# 2. Run smoke tests
./scripts/smoke-tests.sh green

# 3. Switch traffic
kubectl patch ingress purchaseverify-ingress -n invoicetruth-procurement \
  -p '{"spec":{"rules":[{"host":"procurement.example.com","http":{"paths":[{"path":"/api","backend":{"service":{"name":"purchaseverify-backend-green"}}}]}]}}'

# 4. Monitor for 30 minutes
# 5. Decommission blue
```

### Canary Deployment

```yaml
# Argo Rollouts or Flagger canary
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: purchaseverify-backend
spec:
  replicas: 10
  strategy:
    canary:
      steps:
      - setWeight: 10
      - pause: {duration: 10m}
      - setWeight: 30
      - pause: {duration: 10m}
      - setWeight: 50
      - pause: {duration: 10m}
      - setWeight: 100
      analysis:
        templates:
        - templateName: success-rate
      successCondition: result[0] >= 0.99
```

---

## Backup & Recovery

### Database Backup

```bash
# Daily full backup
pg_dump -h $DB_HOST -U $DB_USER -d invoicetruth \
  --schema=public \
  --exclude-table='jobs' \
  --exclude-table='outbox_messages' \
  --exclude-table='inbox_messages' \
  | gzip > /backups/invoicetruth_$(date +%Y%m%d).sql.gz

# Point-in-time recovery (WAL archiving)
# Configure: archive_mode = on, archive_command = 'cp %p /wal_archive/%f'
```

### Disaster Recovery

```bash
# Restore procedure
1. Provision new PostgreSQL instance
2. Restore base backup
3. Replay WAL segments to target timestamp
4. Run alembic upgrade head (idempotent)
5. Verify data integrity
6. Update DNS/ingress to new instance
```

### RTO/RPO Targets

| Metric | Target |
|--------|--------|
| RPO (Data Loss) | < 1 hour (WAL archiving) |
| RTO (Recovery Time) | < 4 hours |
| Backup Retention | 30 days daily, 12 months monthly |

---

## Security Hardening

### Network Policies

```yaml
# k8s/network-policy.yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: purchaseverify-backend
  namespace: invoicetruth-procurement
spec:
  podSelector:
    matchLabels:
      app: purchaseverify-backend
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          name: ingress-nginx
    ports:
    - protocol: TCP
      port: 8000
  - from:
    - podSelector:
        matchLabels:
          app: purchaseverify-frontend
    ports:
    - protocol: TCP
      port: 8000
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: postgresql
    ports:
    - protocol: TCP
      port: 5432
  - to:
    - podSelector:
        matchLabels:
          app: redis
    ports:
    - protocol: TCP
      port: 6379
```

### Pod Security Standards

```yaml
# Restricted PSP / Pod Security Admission
apiVersion: v1
kind: Pod
metadata:
  name: purchaseverify-backend
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    fsGroup: 1000
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: backend
    securityContext:
      allowPrivilegeEscalation: false
      capabilities:
        drop: ["ALL"]
      readOnlyRootFilesystem: true
```

---

## Troubleshooting

### Common Issues

| Issue | Symptoms | Resolution |
|-------|----------|------------|
| Migration stuck | `alembic upgrade head` hangs | Check for long-running transactions, `pg_locks` |
| RLS not working | Cross-tenant data visible | Verify `app.tenant_id` set in middleware |
| Matching slow | > 5s per invoice | Check indexes, analyze tables, increase `work_mem` |
| Verification errors | Findings not generated | Check rule config, tolerance values |
| Duplicate detection false positives | Legitimate invoices flagged | Adjust `duplicate_threshold`, check normalization |

### Debug Commands

```bash
# Check migration status
alembic history --verbose

# Analyze table statistics
ANALYZE VERBOSE purchase_invoices;

# Check RLS policies
SELECT * FROM pg_policies WHERE schemaname = 'public' AND tablename = 'purchase_orders';

# Check index usage
SELECT * FROM pg_stat_user_indexes WHERE relname = 'purchase_invoices';

# Find slow queries
SELECT query, mean_time, calls FROM pg_stat_statements 
WHERE query LIKE '%purchase_%' 
ORDER BY mean_time DESC LIMIT 20;
```

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 0.9.0 | 2026-12-08 | Initial Phase 09 release |