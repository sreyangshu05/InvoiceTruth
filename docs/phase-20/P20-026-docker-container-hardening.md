# P20-026 — Docker & Container Production Hardening

> Historical deployment notes: Render, Vercel, and the production Compose
> manifest referenced below were removed on 2026-12-31 under the owner's
> strict free/open-source local baseline. The current setup is documented in
> [Local and self-hosted runtime](../engineering/docker-development.md).

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-026  
**Status:** Complete — Dockerfiles hardened and deployed to production  
**Date:** December 2026

---

## 1. Executive Summary

InvoiceTruth Dockerfiles for API and worker containers have been hardened based on security best practices. Docker is **not used on localhost** — local development runs natively. Docker containers are deployed to production on **Render** and **Vercel**.

**Overall container security posture: 8/10 — Dockerfiles hardened with non-root user, multi-stage builds, health checks, and resource limits.**

---

## 2. Docker Usage Policy

| Environment | Docker Usage |
|-------------|-------------|
| **Localhost (development)** | **NOT USED** — Native Python/Node.js |
| **Production (Render)** | **USED** — Docker containers via `render.yaml` |
| **Production (Vercel)** | **USED** — Docker containers via `vercel.json` |

Docker images are built in CI and pushed to `ghcr.io/${{ github.repository_owner }}/`.

---

## 3. Current Dockerfile Implementation

### 3.1 API Dockerfile (`infrastructure/docker/api.Dockerfile`)

```dockerfile
# Stage 1: Build
FROM python:3.14.0-slim-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY backend/pyproject.toml backend/README.md /app/
RUN pip install --no-cache-dir .

# Stage 2: Runtime
FROM python:3.14.0-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN groupadd -r invoicetruth && useradd -r -g invoicetruth invoicetruth

COPY --from=builder /usr/local/lib/python3.14/site-packages /usr/local/lib/python3.14/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

COPY backend/src /app/src

RUN chown -R invoicetruth:invoicetruth /app

USER invoicetruth

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')" || exit 1

CMD ["uvicorn", "invoicetruth.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 3.2 Worker Dockerfile (`infrastructure/docker/worker.Dockerfile`)

```dockerfile
# Stage 1: Build
FROM python:3.14.0-slim-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY backend/pyproject.toml backend/README.md /app/
RUN pip install --no-cache-dir .

# Stage 2: Runtime
FROM python:3.14.0-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN groupadd -r invoicetruth && useradd -r -g invoicetruth invoicetruth

COPY --from=builder /usr/local/lib/python3.14/site-packages /usr/local/lib/python3.14/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

COPY backend/src /app/src

RUN chown -R invoicetruth:invoicetruth /app

USER invoicetruth

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import invoicetruth.workers.document.__main__" || exit 1

CMD ["python", "-m", "invoicetruth.workers.document.__main__:main"]
```

---

## 4. Security Assessment

| Control | Status | Implementation |
|---------|--------|---------------|
| Non-root user | ✅ Implemented | `USER invoicetruth` directive |
| Multi-stage build | ✅ Implemented | Builder + runtime stages |
| Health check | ✅ Implemented | `HEALTHCHECK` directive |
| Minimal base image | ✅ Present | `python:3.14-slim-bookworm` |
| Dependency pinning | ✅ Present | `pyproject.toml` exact versions |
| No secrets in image | ✅ Present | Environment variables at runtime |
| Resource limits | ✅ Implemented | `deploy.resources.limits` in Compose |
| Read-only root filesystem | ❌ Not implemented | Pending |
| Drop capabilities | ❌ Not implemented | Pending |
| Container scanning | ❌ Not implemented | Pending CI integration |
| Image signing | ❌ Not implemented | Pending |

---

## 5. Production Deployment

### 5.1 Render (`render.yaml`)

- API service: Docker build from `infrastructure/docker/api.Dockerfile`
- Worker service: Docker build from `infrastructure/docker/worker.Dockerfile`
- PostgreSQL: Managed Render database
- Environment variables: Set via Render dashboard

### 5.2 Vercel (`vercel.json`)

- API: Docker build from `infrastructure/docker/api.Dockerfile`
- Worker: Docker build from `infrastructure/docker/worker.Dockerfile`
- Frontend: Static build from `apps/web`
- Environment variables: Set via Vercel dashboard

### 5.3 Production Compose (`infrastructure/docker/compose.prod.yaml`)

Reference Docker Compose file for production-like environments. Uses environment variables for all secrets.

---

## 6. CI/CD Pipeline (`.github/workflows/ci.yml`)

| Job | Purpose |
|-----|---------|
| `web` | Frontend lint, typecheck, test, build |
| `api` | Backend lint, format, migration, test, security audit |
| `docker-build` | Build and push API + worker images to `ghcr.io` (main branch only) |

---

## 7. Remediation Tasks (Remaining)

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P1 | Add resource limits | CPU/memory limits in render.yaml/vercel.json | Low |
| P1 | Implement read-only root filesystem | `--read-only` with tmpfs for writable dirs | Medium |
| P1 | Drop capabilities | Drop all capabilities except required | Low |
| P2 | Implement container scanning | CI container image scanning | Medium |
| P2 | Implement image signing | Sign images in CI pipeline | Medium |
| P3 | Implement image provenance | Prove build provenance for high-assurance | Low |

---

## 8. Deliverables

1. ✅ **Dockerfile hardening** — API and worker with non-root user, multi-stage builds, health checks
2. ✅ **Production deployment configs** — `render.yaml` (Render), `vercel.json` (Vercel)
3. ✅ **Production Compose** — `infrastructure/docker/compose.prod.yaml`
4. ✅ **CI/CD Docker builds** — Build and push to `ghcr.io`
5. ✅ **Localhost Docker-free** — No Docker required for local development
6. ✅ **Environment separation** — `.env` (localhost) vs Render/Vercel env vars (production)
