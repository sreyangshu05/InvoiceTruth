# EntityLink Deployment Guide

## Overview

This guide covers deploying the EntityLink module (Phase 08) in production and development environments.

## Prerequisites

### Infrastructure
| Component | Version | Notes |
|-----------|---------|-------|
| PostgreSQL | 15+ | With `pg_trgm` extension for fuzzy matching |
| Python | 3.14+ | As per `.python-version` |
| Node.js | 24.6+ | For frontend build |
| Redis | 7+ | Optional, for caching |
| MinIO/S3 | Latest | Object storage |

### Python Dependencies
Key packages in `requirements.lock`:
```
rapidfuzz==3.14.7    # Fuzzy matching
pypdfium2==4.30.0    # PDF processing
pillow==10.2.0       # Image processing
sqlalchemy==2.0.30   # ORM
fastapi==0.110.0     # Web framework
alembic==1.13.1      # Migrations
```

## Local Development Setup

### 1. Environment Setup
```bash
# Clone repository
git clone <repo>
cd InvoiceTruth

# Copy environment template
cp .env.example .env

# Edit .env with local values
# Required for EntityLink:
INVOICETRUTH_OCR_PDF_TEXT_ENABLED=true
INVOICETRUTH_OCR_CLASSIFICATION_PROVIDER=rule_based
INVOICETRUTH_OCR_EXTRACTION_PROVIDER=rule_based
INVOICETRUTH_OCR_TESSERACT_ENABLED=true
INVOICETRUTH_OCR_TESSERACT_EXECUTABLE=/path/to/tesseract
```

### 2. Database Setup
```bash
# Start PostgreSQL (Docker)
docker compose up -d postgres

# Apply migrations
cd backend
alembic upgrade head

# Seed development data
python scripts/db-seed.py
```

### 3. Start Services
```bash
# Terminal 1: API
cd backend
.venv/Scripts/python -m uvicorn invoicetruth.api.app:app --reload

# Terminal 2: Worker
cd backend
.venv/Scripts/python -m invoicetruth.workers.document

# Terminal 3: Frontend
cd apps/web
npm run dev
```

### 4. Verify
- API: http://127.0.0.1:8000/healthz
- Frontend: http://127.0.0.1:5173
- API Docs: http://127.0.0.1:8000/api/docs

## Production Deployment

### Database
```sql
-- PostgreSQL 15+ with required extensions
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Run migrations
alembic upgrade head
```

### Object Storage (MinIO/S3)
```yaml
# docker-compose.yml
minio:
  image: minio/minio:RELEASE.2025-09-07T16-13-09Z
  command: server /data --console-address ":9001"
  environment:
    MINIO_ROOT_USER: ${MINIO_ROOT_USER}
    MINIO_ROOT_PASSWORD: ${MINIO_ROOT_PASSWORD}
  volumes:
    - minio_data:/data
  healthcheck:
    test: ["CMD", "curl", "-f", "http://127.0.0.1:9000/minio/health/live"]
```

### Environment Variables (Production)
```bash
# Required for EntityLink
INVOICETRUTH_OCR_PDF_TEXT_ENABLED=true
INVOICETRUTH_OCR_CLASSIFICATION_PROVIDER=rule_based
INVOICETRUTH_OCR_EXTRACTION_PROVIDER=rule_based
INVOICETRUTH_OCR_TESSERACT_ENABLED=false
INVOICETRUTH_OCR_AWS_TEXTRACT_ENABLED=true
INVOICETRUTH_OCR_AWS_ACCESS_KEY_ID=xxx
INVOICETRUTH_OCR_AWS_SECRET_ACCESS_KEY=xxx
INVOICETRUTH_OCR_AWS_REGION=us-east-1

# Cloud OCR providers (choose one)
INVOICETRUTH_OCR_AZURE_DI_ENABLED=false
INVOICETRUTH_OCR_GOOGLE_DAI_ENABLED=false

# Matching configuration
INVOICETRUTH_ENTITYLINK_MATCHING_WEIGHTS='{"identifier":0.4,"name":0.25,"address":0.2,"contact":0.15}'
INVOICETRUTH_ENTITYLINK_THRESHOLDS='{"high":0.85,"medium":0.65,"low":0.4}'

# Object storage
INVOICETRUTH_OBJECT_STORAGE_BACKEND=s3
INVOICETRUTH_OBJECT_STORAGE_ENDPOINT=https://s3.amazonaws.com
INVOICETRUTH_OBJECT_STORAGE_BUCKET=invoicetruth-prod
INVOICETRUTH_OBJECT_STORAGE_ACCESS_KEY=xxx
INVOICETRUTH_OBJECT_STORAGE_SECRET_KEY=xxx
INVOICETRUTH_OBJECT_STORAGE_REGION=us-east-1
INVOICETRUTH_OBJECT_STORAGE_USE_SSL=true
```

### Database Connection Pooling
```bash
INVOICETRUTH_DATABASE_POOL_SIZE=20
INVOICETRUTH_DATABASE_POOL_TIMEOUT_SECONDS=30
```

### Worker Configuration
```bash
INVOICETRUTH_WORKER_CONCURRENCY=4
INVOICETRUTH_WORKER_POLL_INTERVAL_SECONDS=1
INVOICETRUTH_JOB_MAX_ATTEMPTS=3
INVOICETRUTH_JOB_VISIBILITY_TIMEOUT_SECONDS=120
```

### Security
```bash
# TLS required in production
INVOICETRUTH_API_PUBLIC_BASE_URL=https://api.invoicetruth.com
INVOICETRUTH_WEB_ORIGIN=https://app.invoicetruth.com
INVOICETRUTH_SESSION_COOKIE_SECURE=true
INVOICETRUTH_SESSION_SECRET=<32+ char secret from secret manager>
```

## Docker Deployment

### Dockerfile (Backend)
```dockerfile
FROM python:3.14-slim

WORKDIR /app
COPY backend/requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock

COPY backend/src ./src
COPY backend/alembic ./alembic
COPY backend/alembic.ini .

ENV PYTHONPATH=/app/src

CMD ["python", "-m", "uvicorn", "invoicetruth.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Docker Compose (Production)
```yaml
services:
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - INVOICETRUTH_DATABASE_URL=postgresql+psycopg://user:pass@db:5432/invoicetruth
      - INVOICETRUTH_OBJECT_STORAGE_ENDPOINT=http://minio:9000
    depends_on:
      - db
      - minio
    deploy:
      replicas: 3
      resources:
        limits:
          memory: 2G
          cpus: '1.5'

  worker:
    build: .
    command: python -m invoicetruth.workers.document
    environment:
      - INVOICETRUTH_DATABASE_URL=postgresql+psycopg://user:pass@db:5432/invoicetruth
    depends_on:
      - db
    deploy:
      replicas: 2

  db:
    image: postgres:15
    environment:
      POSTGRES_DB: invoicetruth
      POSTGRES_USER: invoicetruth
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    secrets:
      - db_password

  minio:
    image: minio/minio:latest
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER_FILE: /run/secrets/minio_user
      MINIO_ROOT_PASSWORD_FILE: /run/secrets/minio_password
    volumes:
      - minio_data:/data

volumes:
  pgdata:
  minio_data:

secrets:
  db_password:
    external: true
  minio_user:
    external: true
  minio_password:
    external: true
```

## Kubernetes Deployment

### Namespace & ConfigMap
```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: invoicetruth
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: entitylink-config
  namespace: invoicetruth
data:
  INVOICETRUTH_ENTITYLINK_MATCHING_WEIGHTS: '{"identifier":0.4,"name":0.25,"address":0.2,"contact":0.15}'
  INVOICETRUTH_ENTITYLINK_THRESHOLDS: '{"high":0.85,"medium":0.65,"low":0.4}'
```

### Deployment
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: entitylink-api
  namespace: invoicetruth
spec:
  replicas: 3
  selector:
    matchLabels:
      app: entitylink-api
  template:
    metadata:
      labels:
        app: entitylink-api
    spec:
      containers:
      - name: api
        image: invoicetruth/api:v0.0.1
        ports:
        - containerPort: 8000
        envFrom:
        - configMapRef:
            name: entitylink-config
        - secretRef:
            name: entitylink-secrets
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "1Gi"
            cpu: "500m"
        livenessProbe:
          httpGet:
            path: /healthz
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /readyz
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
```

### Worker Deployment
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: entitylink-worker
  namespace: invoicetruth
spec:
  replicas: 2
  selector:
    matchLabels:
      app: entitylink-worker
  template:
    spec:
      containers:
      - name: worker
        image: invoicetruth/worker:v0.0.1
        command: ["python", "-m", "invoicetruth.workers.document"]
        envFrom:
        - configMapRef:
            name: entitylink-config
        - secretRef:
            name: entitylink-secrets
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "1Gi"
            cpu: "500m"
```

### Ingress
```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: entitylink-ingress
  namespace: invoicetruth
  annotations:
    nginx.ingress.kubernetes.io/proxy-body-size: "50m"
    cert-manager.io/cluster-issuer: "letsencrypt-prod"
spec:
  tls:
  - hosts:
    - api.invoicetruth.com
    secretName: entitylink-tls
  rules:
  - host: api.invoicetruth.com
    http:
      paths:
      - path: /api/v1/entitylink
        pathType: Prefix
        backend:
          service:
            name: entitylink-api
            port:
              number: 8000
```

## Monitoring & Observability

### Health Endpoints
```
GET /healthz          # Liveness
GET /readyz           # Readiness (DB, storage, queue)
GET /metrics          # Prometheus metrics
```

### Key Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `entitylink_jobs_total` | Counter | Jobs by status |
| `entitylink_job_duration_seconds` | Histogram | Job duration |
| `entitylink_match_decisions_total` | Counter | Decisions by action |
| `entitylink_match_score` | Histogram | Composite scores |
| `entitylink_candidate_generation_duration` | Histogram | Candidate gen latency |
| `entitylink_provider_errors_total` | Counter | Provider errors |

### Health Checks
```python
# /readyz checks:
# - Database connectivity
# - Object storage connectivity
# - Queue processing
# - Migration status
```

### Logging
```python
# Structured JSON logging
{
  "timestamp": "2026-12-08T10:00:00Z",
  "level": "INFO",
  "service": "entitylink",
  "trace_id": "corr-123",
  "message": "Match decision recorded",
  "entity_id": "uuid",
  "action": "confirm"
}
```

## Backup & Recovery

### Database Backup
```bash
# Daily automated
pg_dump -h $DB_HOST -U $DB_USER -d invoicetruth \
  --exclude-table-data=entity_audit_events \
  | gzip > s3://bucket/backups/entitylink-$(date +%F).sql.gz

# Point-in-time recovery
# Enable WAL archiving
```

### Object Storage Backup
```bash
# Cross-region replication
aws s3 sync s3://invoicetruth-prod s3://invoicetruth-backup --storage-class GLACIER
```

### Disaster Recovery
```bash
# RTO: 4 hours, RPO: 1 hour
# 1. Restore DB from latest backup
# 2. Restore object storage from cross-region replica
# 3. Run migrations
# 4. Verify health endpoints
# 5. Update DNS
```

## Security Hardening

### Network
```yaml
# Network policies
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: entitylink-network-policy
spec:
  podSelector:
    matchLabels:
      app: entitylink-api
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          name: ingress-nginx
    ports:
    - protocol: TCP
      port: 8000
```

### Secrets Management
```yaml
# External secrets operator
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: entitylink-secrets
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: aws-secretsmanager
    kind: ClusterSecretStore
  target:
    name: entitylink-secrets
  data:
  - secretKey: INVOICETRUTH_SESSION_SECRET
    remoteRef:
      key: invoicetruth/prod/session_secret
  - secretKey: INVOICETRUTH_OBJECT_STORAGE_SECRET_KEY
    remoteRef:
      key: invoicetruth/prod/minio_secret
```

## CI/CD Pipeline

### GitHub Actions
```yaml
name: EntityLink Deploy
on:
  push:
    branches: [main]
    paths:
      - 'backend/src/invoicetruth/entitylink/**'
      - 'backend/alembic/versions/0018_entitylink.py'

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: '3.14'}
      - run: cd backend && pip install -r requirements.lock
      - run: cd backend && python -m pytest tests/ -k entitylink -v

  build:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/build-push-action@v5
        with:
          context: backend
          push: true
          tags: ghcr.io/invoicetruth/entitylink-api:${{ github.sha }}

  deploy:
    needs: build
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    steps:
      - uses: azure/k8s-set-context@v3
      - uses: azure/k8s-deploy@v4
        with:
          manifests: |
            k8s/namespace.yaml
            k8s/configmap.yaml
            k8s/deployment-api.yaml
            k8s/deployment-worker.yaml
            k8s/ingress.yaml
```

## Rollback Procedure
```bash
# Quick rollback (last 3 versions)
kubectl rollout undo deployment/entitylink-api -n invoicetruth

# Specific version
kubectl rollout undo deployment/entitylink-api -n invoicetruth --to-revision=5

# Verify
kubectl rollout status deployment/entitylink-api -n invoicetruth
curl https://api.invoicetruth.com/healthz
```

## Troubleshooting

### Common Issues

| Issue | Diagnosis | Resolution |
|-------|-----------|------------|
| Matching slow | Check candidate generation | Add indexes, reduce candidate pool |
| High conflict rate | Review identifier validation | Enable identifier verification |
| Worker stuck | Check job status, logs | Restart worker, check DB locks |
| Memory OOM | Check worker concurrency | Reduce `WORKER_CONCURRENCY` |
| DB connection pool exhausted | Check pool size | Increase `DATABASE_POOL_SIZE` |

### Debug Commands
```bash
# Check job queue
psql -c "SELECT * FROM jobs WHERE job_type LIKE 'entitylink.%' ORDER BY created_at DESC LIMIT 20;"

# Check match candidates
psql -c "SELECT match_category, count(*) FROM match_candidates GROUP BY match_category;"

# Check worker logs
kubectl logs -n invoicetruth -l app=entitylink-worker --tail=100

# Check API metrics
curl https://api.invoicetruth.com/metrics | grep entitylink
```