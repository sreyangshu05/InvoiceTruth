# EntityLink Known Limitations

## Overview

This document lists the current known limitations of the EntityLink implementation. These are not bugs but deliberate design boundaries or areas requiring future work.

## Current Limitations

### 1. Matching Quality

#### 1.1 Name Matching Limitations
| Limitation | Impact | Workaround |
|------------|--------|------------|
| Heavily abbreviated names (e.g., "Intl Biz Mach" vs "International Business Machines") | Low similarity scores | Manual alias creation |
| Transliteration variations (e.g., "北京大学" vs "Peking University") | No match | Manual alias with transliteration type |
| Legal entity suffix variations across jurisdictions | False negatives | Configure jurisdiction-specific suffixes |
| Common words dominating (e.g., "Services", "Solutions", "Group") | False positives | Configure stop words per jurisdiction |

#### 1.2 Address Matching
| Limitation | Impact | Workaround |
|------------|--------|------------|
| International address format variations | Low address scores | Configure address parsers per country |
| Shared building detection (suites, floors) | False "shared_building" | Manual review of shared building indicators |
| PO Box vs street address | False negatives | Normalize PO Box format |

#### 1.3 Contact Matching
| Limitation | Impact | Workaround |
|------------|--------|------------|
| International phone format variations | False negatives | E.164 normalization per country |
| Email subdomain variations (user@sub.domain.com vs user@domain.com) | False negatives | Domain-only matching option |

### 2. Provider Ecosystem

#### 2.1 Cloud OCR Providers
| Provider | Status | Limitation |
|----------|--------|------------|
| AWS Textract | Contract only | Requires AWS credentials, region selection |
| Azure Document Intelligence | Contract only | Requires Azure endpoint + API key |
| Google Document AI | Contract only | Requires GCP project + credentials |
| Tesseract | Implemented | Local only, lower accuracy on complex layouts |

**Impact**: No cloud OCR provider configured by default. Deterministic providers only.

#### 2.2 Classification/Extraction Providers
| Type | Status |
|------|--------|
| Classification | rule_based only |
| Extraction | rule_based only |
| Layout Analysis | Not implemented |

### 3. Infrastructure Dependencies

#### 3.1 Required Services (Not Provided)
| Service | Required For | Status |
|---------|--------------|--------|
| PostgreSQL 15+ | All persistence | External |
| MinIO/S3 | Document storage | External |
| Redis | Caching (optional) | External |
| Keycloak/OIDC | Authentication | External |
| Elasticsearch | Search (future) | Not configured |

#### 3.2 Missing Infrastructure
| Component | Impact |
|-----------|--------|
| ClamAV scanner | Documents stay quarantined |
| MinIO/S3 | Document storage unavailable |
| Cloud OCR | No high-accuracy OCR |
| Elasticsearch | No full-text search |
| Redis | No caching, slower lookups |

### 3. Internationalization

| Area | Limitation |
|------|------------|
| Address parsing | US/CA/UK/DE/FR/IN/JP/CN/SG/AU only |
| Tax ID formats | 25 jurisdictions configured |
| Name parsing | Latin script optimized |
| Currency handling | ISO 4217 only |
| Date formats | ISO 8601 + common locales |

### 4. Downstream Integration

| Module | Status | Limitation |
|--------|--------|------------|
| EvidenceVault | Not implemented | No provenance storage |
| WorkflowFlow | Not implemented | No review workflows |
| PurchaseVerify | Not implemented | No PO matching |
| DeliveryProof | Not implemented | No delivery verification |
| PayMatch | Not implemented | No payment matching |
| Reconciliation | Not implemented | No reconciliation engine |

### 5. Operational Limitations

| Area | Limitation |
|------|------------|
| Horizontal scaling | Workers stateless but not auto-scaled |
| Multi-region | Single-region PostgreSQL |
| Disaster recovery | RPO 1h, RTO 4h (manual) |
| Backup verification | Manual verification |
| Chaos engineering | Not implemented |

### 5. Monitoring & Observability

| Gap | Impact |
|-----|--------|
| Distributed tracing | No OpenTelemetry integration |
| Custom dashboards | Grafana dashboards not provided |
| Alerting rules | Not pre-configured |
| Log aggregation | Structured logs only, no central aggregation |
| SLA monitoring | Not implemented |

### 6. Developer Experience

| Gap | Impact |
|-----|--------|
| LocalStack integration | No local AWS mock |
| Testcontainers config | Not provided |
| Seed data variety | Limited synthetic data |
| API mocking | No WireMock/Pact contracts |
| Contract testing | No consumer-driven contracts |

### 7. Compliance & Certification

| Standard | Status |
|----------|--------|
| SOC 2 Type II | Not started |
| ISO 27001 | Not started |
| GDPR DPIA | Documented, not validated |
| PCI DSS | Not applicable (no card data) |
| HIPAA | Not applicable |
| FedRAMP | Not started |

## Planned Improvements (Roadmap)

### Short Term (Q1 2027)
- [ ] AWS Textract provider implementation
- [ ] Azure Document Intelligence provider
- [ ] Elasticsearch integration for fuzzy name search
- [ ] Redis caching layer
- [ ] Prometheus metrics + Grafana dashboards
- [ ] OpenTelemetry distributed tracing
- [ ] Enhanced address parsing (libpostal integration)

### Medium Term (H1 2027)
- [ ] Azure Document Intelligence provider
- [ ] Google Document AI provider
- [ ] ML-based name matching (fine-tuned embeddings)
- [ ] Active learning from human feedback
- [ ] Graph-based collective resolution
- [ ] EvidenceVault integration
- [ ] WorkflowFlow integration

### Long Term (2027+)
- [ ] Multi-region PostgreSQL (Citus or Aurora)
- [ ] Cross-region replication
- [ ] Auto-scaling workers (KEDA)
- [ ] Chaos engineering integration
- [ ] SOC 2 Type II certification
- [ ] FedRAMP Moderate authorization
- [ ] Advanced reconciliation engine

## Workarounds Summary

| Limitation | Recommended Workaround |
|------------|------------------------|
| No cloud OCR | Use rule_based + Tesseract for development |
| No MinIO | Use filesystem storage backend |
| No Redis | Accept slower lookups |
| No Elasticsearch | Use PostgreSQL pg_trgm |
| No cloud OCR | Rule-based + Tesseract for dev |
| Missing downstream | Implement stub integrations |
| No horizontal scaling | Vertical scaling + connection pooling |
| No distributed tracing | Structured logs + correlation IDs |

## Acceptance Criteria for Production

Before considering EntityLink production-ready:

- [ ] At least one cloud OCR provider configured and tested
- [ ] MinIO/S3 object storage operational
- [ ] PostgreSQL with RLS policies verified
- [ ] All 301 backend tests passing
- [ ] 28 frontend tests passing
- [ ] Security audit completed
- [ ] Load testing (1000 docs/hour)
- [ ] Chaos engineering experiment passed
- [ ] Runbook documented for all failure modes
- [ ] Runbook tested in staging
- [ ] On-call rotation established