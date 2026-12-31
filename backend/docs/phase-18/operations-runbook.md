# Phase 18 — Operations Runbook

**Version:** 1.0  
**Date:** December 17, 2026

---

## Service Overview

| Component | Technology | Port | Health Check |
|-----------|------------|------|--------------|
| API Server | FastAPI | 8000 | `/health` |
| Worker | Python | - | Job processing |
| SSE Server | FastAPI | 8000 | `/api/v1/notifications/stream` |
| Database | PostgreSQL 14+ | 5432 | `pg_isready` |
| Redis (optional) | Redis 7+ | 6379 | `PING` |

---

## Deployment

### Prerequisites

- Python 3.11+
- PostgreSQL 14+ with UUID, JSONB, enum support
- Redis 7+ (for rate limiting, optional)
- Email provider accounts (Resend recommended)

### Environment Variables

```bash
# Core
DATABASE_URL=postgresql://user:pass@host:5432/invoicetruth
REDIS_URL=redis://host:6379/0
ENCRYPTION_KEY=base64-encoded-32-byte-key
JWT_SECRET=base64-encoded-32-byte-key
NOTIFICATION_SECRET=base64-encoded-32-byte-key

# Email Providers (choose one or more)
RESEND_API_KEY=re_xxxxxxxxxxxx
RESEND_WEBHOOK_SECRET=whsec_xxxxxxxxxxxx
POSTMARK_SERVER_TOKEN=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
POSTMARK_WEBHOOK_TOKEN=your-token
SENDGRID_API_KEY=SG.xxxxxxxxxxxx
SENDGRID_WEBHOOK_SECRET=your-secret
SES_ACCESS_KEY=<aws-access-key-id>
SES_SECRET_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
SES_REGION=us-east-1
SES_WEBHOOK_SECRET=your-secret

# SMTP (if used)
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=user
SMTP_PASSWORD=pass
SMTP_USE_TLS=true

# Web Push
VAPID_PRIVATE_KEY=pem-encoded-private-key
VAPID_PUBLIC_KEY=base64url-encoded-public-key
VAPID_SUBJECT=mailto:admin@invoicetruth.com

# Application
ALLOWED_ORIGINS=https://app.invoicetruth.com,https://admin.invoicetruth.com
LOG_LEVEL=INFO
```

### Database Migrations

```bash
# Run migrations
alembic upgrade head

# Verify
alembic current

# Rollback (if needed)
alembic downgrade -1
```

### Service Startup

```bash
# API Server
uvicorn invoicetruth.main:app --host 0.0.0.0 --port 8000 --workers 4

# Worker (run multiple for throughput)
python -m invoicetruth.jobs.worker

# For SSE, ensure ASGI server supports WebSocket/long-polling
# uvicorn with --ws-per-message-compression
```

---

## Monitoring

### Health Checks

```bash
# API Health
curl -f http://localhost:8000/health

# Database
pg_isready -h localhost -p 5432

# Redis
redis-cli ping

# Worker Status
# Check job queue: SELECT count(*) FROM jobs WHERE status IN ('queued', 'retry');
```

### Key Metrics

| Metric | Target | Alert Threshold |
|--------|--------|-----------------|
| API Latency (p95) | < 200ms | > 500ms |
| Queue Depth | < 100 | > 1000 |
| Job Failure Rate | < 1% | > 5% |
| Email Delivery Rate | > 95% | < 90% |
| Bounce Rate | < 2% | > 5% |
| Complaint Rate | < 0.1% | > 0.5% |
| SSE Connections | Stable | Drop > 50% |
| Push Delivery | > 90% | < 80% |

### Prometheus Metrics (if enabled)

```prometheus
# Notification metrics
notifications_created_total{channel,category,priority}
notifications_delivered_total{channel}
notifications_failed_total{channel,error_type}
notifications_read_total
email_bounces_total{provider,type}
email_complaints_total{provider}
email_suppressions_total{reason}
realtime_connections_active
push_sent_total{push_result}
digest_generated_total{frequency}
reminder_sent_total{reminder_type}
```

---

## Common Operations

### Check Queue Status

```bash
# View queue
psql -c "SELECT job_type, status, count(*) FROM jobs GROUP BY job_type, status;"

# Stuck jobs
psql -c "SELECT * FROM jobs WHERE status = 'processing' AND locked_at < NOW() - INTERVAL '10 minutes';"

# Dead letter
psql -c "SELECT * FROM dead_letter_jobs ORDER BY created_at DESC LIMIT 20;"
```

### Retry Failed Jobs

```bash
# Via API
curl -X POST http://localhost:8000/api/v1/admin/jobs/{job_id}/retry \
  -H "Authorization: Bearer $TOKEN"

# Or via SQL (reset to queued)
psql -c "UPDATE jobs SET status = 'queued', available_at = NOW() WHERE id = 'job-uuid';"
```

### Cancel Stuck Job

```bash
# Via API
curl -X POST http://localhost:8000/api/v1/admin/jobs/{job_id}/cancel \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"reason": "Stuck in processing"}'

# Or via SQL
psql -c "UPDATE jobs SET status = 'cancelled' WHERE id = 'job-uuid';"
```

### Check Provider Health

```bash
# Via API
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/admin/notifications/providers/health

# Or check specific provider
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/admin/notifications/providers/{config_id}/health
```

### Reset Circuit Breaker

```bash
# Via API (update provider)
curl -X PATCH http://localhost:8000/api/v1/admin/notifications/providers/{config_id} \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"is_active": true}'
```

### View Delivery Logs

```bash
# Recent failures
psql -c "
SELECT n.event_type, nr.status, nda.provider_name, nda.error_class, nda.error_message
FROM notification_delivery_attempts nda
JOIN notification_recipients nr ON nda.recipient_id = nr.recipient_id
JOIN notifications n ON nr.notification_id = n.notification_id
WHERE nda.status IN ('failed', 'bounced', 'rejected', 'complained')
ORDER BY nda.created_at DESC LIMIT 20;
"

# Bounce details
psql -c "
SELECT es.email_lower, es.reason, es.provider, es.suppressed_at
FROM email_suppressions es
WHERE es.expires_at IS NULL OR es.expires_at > NOW()
ORDER BY es.suppressed_at DESC LIMIT 50;
"
```

### Suppression Management

```bash
# Add manual suppression
psql -c "
INSERT INTO email_suppressions (suppression_id, email_lower, reason, source, notes, created_by_user_id)
VALUES (gen_random_uuid(), 'bad@example.com', 'manual_block', 'manual_admin', 'Spam reported by user', 'admin-uuid');
"

# Remove suppression
psql -c "DELETE FROM email_suppressions WHERE email_lower = 'user@example.com';"

# Sync from provider (example: Resend)
# Use API: POST /api/v1/admin/notifications/suppressions/sync
```

### Clean Up Expired Suppressions

```bash
# Run cleanup
curl -X POST http://localhost:8000/api/v1/admin/notifications/suppressions/cleanup \
  -H "Authorization: Bearer $TOKEN"

# Or via SQL
psql -c "DELETE FROM email_suppressions WHERE expires_at IS NOT NULL AND expires_at <= NOW();"
```

### Generate Digests Manually

```bash
# All due digests
curl -X POST http://localhost:8000/api/v1/admin/notifications/digests/generate \
  -H "Authorization: Bearer $TOKEN"

# Or via worker (cron job)
# Should run daily at 8 AM UTC for daily, Monday 8 AM for weekly
```

### Process Reminders

```bash
# Trigger reminder processing
curl -X POST http://localhost:8000/api/v1/admin/notifications/reminders/process \
  -H "Authorization: Bearer $TOKEN"

# Or via scheduled job (every hour)
```

### Generate Test Notification

```bash
# Email test
curl -X POST http://localhost:8000/api/v1/admin/notifications/providers/{config_id}/test \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"to_email": "test@example.com", "subject": "Test", "html_body": "<p>Test</p>", "text_body": "Test"}'

# Push test
curl -X POST http://localhost:8000/api/v1/notifications/push/test \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title": "Test", "body": "Test push", "tag": "test"}'
```

---

## Incident Response

### Email Delivery Issues

**Symptom:** Low delivery rate, high bounce rate

**Diagnosis:**
```bash
# Check provider health
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/admin/notifications/providers/health

# Check bounce rate
psql -c "
SELECT provider_name, status, count(*)
FROM notification_delivery_attempts
WHERE channel = 'email' AND created_at > NOW() - INTERVAL '24 hours'
GROUP BY provider_name, status;
"
```

**Resolution:**
1. Check provider dashboard for issues
2. Verify sender domain reputation
3. Check suppression list for false positives
4. Reduce rate limits temporarily
5. Failover to backup provider

### Queue Backlog

**Symptom:** Jobs piling up, processing slow

**Diagnosis:**
```bash
# Queue depth
psql -c "SELECT status, count(*) FROM jobs GROUP BY status;"

# Worker count
psql -c "SELECT DISTINCT locked_by FROM jobs WHERE locked_by IS NOT NULL;"

# Processing time
psql -c "
SELECT avg(EXTRACT(EPOCH FROM (completed_at - locked_at))) * 1000 as avg_ms
FROM jobs WHERE status = 'completed' AND completed_at > NOW() - INTERVAL '1 hour';
"
```

**Resolution:**
1. Scale up workers
2. Check for stuck jobs (cancel if needed)
3. Check database performance
4. Increase worker concurrency

### SSE Connection Drops

**Symptom:** Users not receiving real-time updates

**Diagnosis:**
```bash
# Check connection count
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/admin/notifications/realtime/stats

# Check for errors in logs
grep -i "sse\|eventsource\|stream" /var/log/invoicetruth/api.log
```

**Resolution:**
1. Check load balancer timeouts (increase to > 60s)
2. Verify nginx proxy buffering disabled (`proxy_buffering off`)
3. Check client reconnection logic
4. Scale SSE workers

### Push Notifications Not Delivering

**Symptom:** Push notifications not appearing

**Diagnosis:**
```bash
# Check subscription count
psql -c "SELECT count(*) FROM push_subscriptions WHERE active = true;"

# Check VAPID keys match
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/api/v1/notifications/push/vapid-key

# Test push
curl -X POST http://localhost:8000/api/v1/notifications/push/test \
  -H "Authorization: Bearer $TOKEN"
```

**Resolution:**
1. Verify VAPID keys match client/server
2. Check service worker registered
3. Check browser permissions
4. Verify FCM/APNs not required (Web Push only)

---

## Backup & Recovery

### Database Backup

```bash
# Full backup
pg_dump -h localhost -U postgres invoicetruth > backup_$(date +%Y%m%d).sql

# Compressed
pg_dump -h localhost -U postgres invoicetruth | gzip > backup_$(date +%Y%m%d).sql.gz

# Point-in-time recovery (WAL archiving required)
# Configure archive_command in postgresql.conf
```

### Restore

```bash
# Full restore
psql -h localhost -U postgres -d invoicetruth < backup_20261217.sql

# Point-in-time (requires base backup + WAL)
# pg_basebackup for base, then replay WAL
```

### Configuration Backup

```bash
# Export configs
pg_dump -h localhost -U postgres invoicetruth \
  -t delivery_provider_configs \
  -t notification_templates \
  -t notification_template_versions \
  -t notification_channels \
  -t user_notification_preferences \
  -t organization_notification_policies \
  > configs_backup.sql
```

---

## Scaling

### Horizontal Scaling

| Component | Scaling Strategy |
|-----------|------------------|
| API Server | Add instances behind load balancer |
| Worker | Add instances (increase concurrency) |
| SSE | Add instances (sticky sessions or Redis pub/sub) |
| Database | Read replicas, connection pooling |
| Redis | Cluster mode |

### Worker Tuning

```python
# invoicetruth/jobs/worker.py settings
job_visibility_timeout_seconds = 300  # 5 min
worker_poll_interval_seconds = 5      # Poll interval
job_max_attempts = 3                  # Retry limit

# For high throughput:
# - Increase worker count
# - Decrease poll interval (min 1s)
# - Use connection pooling (pgbouncer)
```

### Database Tuning

```sql
-- Indexes for common queries
CREATE INDEX CONCURRENTLY idx_notifications_org_status ON notifications (organization_id, status);
CREATE INDEX CONCURRENTLY idx_recipients_user_status ON notification_recipients (user_id, status);
CREATE INDEX CONCURRENTLY idx_delivery_attempts_notif ON notification_delivery_attempts (notification_id);

-- Partitioning for large tables
-- ALTER TABLE notifications PARTITION BY RANGE (created_at);
-- CREATE TABLE notifications_2026_12 PARTITION OF notifications FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');
```

---

## Upgrades

### Version Upgrade

```bash
# 1. Backup database
pg_dump ... > pre_upgrade_backup.sql

# 2. Pull new code
git pull origin main

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run migrations
alembic upgrade head

# 5. Restart services
systemctl restart invoicetruth-api
systemctl restart invoicetruth-worker

# 6. Verify
curl -f http://localhost:8000/health
```

### Rollback

```bash
# 1. Restore database
psql -d invoicetruth < pre_upgrade_backup.sql

# 2. Revert code
git checkout previous-tag

# 3. Downgrade migrations (if needed)
alembic downgrade -1

# 4. Restart
systemctl restart invoicetruth-api invoicetruth-worker
```

---

## Troubleshooting Quick Reference

| Symptom | Check | Fix |
|---------|-------|-----|
| 500 errors | Logs, DB connection | Restart DB, check credentials |
| Slow API | DB locks, missing indexes | Add indexes, check long queries |
| Emails not sending | Provider health, credentials | Check provider dashboard, verify keys |
| High bounce rate | Suppression list, invalid emails | Clean list, check suppressions |
| Queue stuck | Worker count, dead jobs | Scale workers, cancel dead jobs |
| SSE disconnects | LB timeout, nginx buffering | Increase timeouts, disable buffering |
| Push not working | VAPID keys, service worker | Verify keys, check SW registration |
| High memory | Worker leaks, large payloads | Restart workers, check payload size |

---

## Support Contacts

| Issue | Contact |
|-------|---------|
| Infrastructure | DevOps Team |
| Email Providers | Provider Support |
| Database | DBA Team |
| Security | Security Team |
| Application | Backend Team |

---

*End of Operations Runbook*
