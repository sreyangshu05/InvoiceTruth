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
