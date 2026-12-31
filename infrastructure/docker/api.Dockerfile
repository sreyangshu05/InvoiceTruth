# Stage 1: Build
FROM python:3.14.0-slim-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY backend/pyproject.toml backend/README.md /app/
COPY backend/src /app/src
RUN pip install --no-cache-dir .

# Stage 2: Runtime
FROM python:3.14.0-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    PORT=8000

WORKDIR /app

# Create non-root user
RUN groupadd -r invoicetruth && useradd -r -g invoicetruth invoicetruth

# Copy installed dependencies from builder
COPY --from=builder /usr/local/lib/python3.14/site-packages /usr/local/lib/python3.14/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY backend/src /app/src

# Change ownership to non-root user
RUN chown -R invoicetruth:invoicetruth /app

USER invoicetruth

EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD-SHELL python -c "import os, urllib.request; urllib.request.urlopen('http://localhost:' + os.getenv('PORT', '8000') + '/healthz')" || exit 1

CMD ["sh", "-c", "exec uvicorn invoicetruth.api.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
