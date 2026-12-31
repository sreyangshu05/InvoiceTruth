# P20-027 — Network Security & Infrastructure Access Controls

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-027  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Executive Summary

InvoiceTruth's network security architecture is designed but not yet implemented in production. The Docker Compose file provides basic networking for development, but production requires a VPC with public/private subnets, security groups, NACLs, TLS termination, and restricted access to internal services.

**Overall network security posture: 4/10 — Architecture designed; no production network infrastructure provisioned.**

---

## 2. Network Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         INTERNET                                         │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     EDGE LAYER                                           │
│  DNS (Route 53/Cloudflare)  │  TLS Certificates  │  WAF                   │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     PUBLIC SUBNET                                        │
│  Application Load Balancer (HTTPS termination)                            │
│  NAT Gateway (outbound internet for private subnets)                      │
└─────────────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     PRIVATE SUBNET - API                                 │
│  API Containers (port 8000)                                               │
│  Security Group: Allow 443 from ALB, 8000 from ALB only                   │
└─────────────────────────────────────────────────────────────────────────┐
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     PRIVATE SUBNET - WORKERS                             │
│  Worker Containers                                                       │
│  Security Group: Allow 8000 from API only                                 │
└─────────────────────────────────────────────────────────────────────────┐
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     PRIVATE SUBNET - DATABASE                            │
│  PostgreSQL (port 5432)                                                   │
│  Security Group: Allow 5432 from API/Workers only                         │
└─────────────────────────────────────────────────────────────────────────┐
                              │
┌─────────────────────────────────────────────────────────────────────────┐
│                     PRIVATE SUBNET - OBJECT STORAGE                       │
│  S3 Bucket (VPC Endpoint, no public access)                               │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Network Security Controls

| Control | Implementation | Status | Production Gap |
|---------|---------------|--------|----------------|
| Public/private subnet separation | Not implemented | ❌ Missing | Required for production |
| Security groups | Not implemented | ❌ Missing | Least privilege access |
| NACLs | Not implemented | ❌ Missing | Additional network layer |
| TLS encryption | Config validates HTTPS in production | ✅ Implemented in config | Certificates not provisioned |
| Web application firewall | Not implemented | ❌ Missing | Recommended for DDoS protection |
| Private service endpoints | Not implemented | ❌ Missing | S3 VPC endpoint, Secrets Manager VPC endpoint |
| Egress controls | Not implemented | ⚠️ Partial | Required for outbound restrictions |
| Bastion host | Not implemented | ❌ Missing | Required for administrative access |
| VPN/private connectivity | Not implemented | ❌ Missing | Required for admin access |

---

## 4. Security Group Rules

### 4.1 Application Load Balancer Security Group

| Direction | Source | Port | Protocol | Purpose |
|-----------|--------|------|----------|---------|
| Inbound | 0.0.0.0/0 | 443 | HTTPS | Customer access |
| Inbound | 0.0.0.0/0 | 80 | HTTP | Redirect to HTTPS |
| Outbound | API subnets | 8000 | HTTP | Forward to API |

### 4.2 API Subnet Security Group

| Direction | Source | Port | Protocol | Purpose |
|-----------|--------|------|----------|---------|
| Inbound | ALB Security Group | 8000 | HTTP | Receive traffic from ALB |
| Outbound | Database Security Group | 5432 | TCP | Database access |
| Outbound | Object Storage Security Group | 443 | HTTPS | Object storage access |
| Outbound | Secret Manager Security Group | 443 | HTTPS | Secret retrieval |
| Outbound | Payment Providers | 443 | HTTPS | Payment processing |
| Outbound | OIDC Provider | 443 | HTTPS | Authentication |

### 4.3 Worker Subnet Security Group

| Direction | Source | Port | Protocol | Purpose |
|-----------|--------|------|----------|---------|
| Inbound | API Security Group | 8000 | HTTP | Internal communication |
| Outbound | Database Security Group | 5432 | TCP | Database access |
| Outbound | Object Storage Security Group | 443 | HTTPS | Object storage access |
| Outbound | Payment Providers | 443 | HTTPS | Payment processing |

### 4.4 Database Subnet Security Group

| Direction | Source | Port | Protocol | Purpose |
|-----------|--------|------|----------|---------|
| Inbound | API Security Group | 5432 | TCP | Database access |
| Inbound | Worker Security Group | 5432 | TCP | Database access |
| Outbound | None | - | - | No outbound required |

### 4.5 Object Storage Subnet Security Group

| Direction | Source | Port | Protocol | Purpose |
|-----------|--------|------|----------|---------|
| Inbound | API Security Group | 443 | HTTPS | Object storage access |
| Inbound | Worker Security Group | 443 | HTTPS | Object storage access |

---

## 5. NACL Rules (Inbound)

| Rule # | Source | Port | Protocol | Action | Purpose |
|--------|--------|------|----------|--------|---------|
| 100 | 0.0.0.0/0 | 443 | TCP | ALLOW | HTTPS inbound |
| 110 | API Subnet | 8000 | TCP | ALLOW | API communication |
| 120 | API Subnet | 5432 | TCP | ALLOW | Database access |
| 32767 | 0.0.0.0/0 | ALL | ALL | DENY | Deny all other traffic |

---

## 6. Egress Controls

| Destination | Port | Protocol | Purpose | Status |
|-------------|------|----------|---------|--------|
| Payment Providers | 443 | HTTPS | Payment processing | Required |
| OIDC Provider | 443 | HTTPS | Authentication | Required |
| Secret Manager | 443 | HTTPS | Secret retrieval | Required |
| Email Provider | 443/587 | SMTP/HTTPS | Email delivery | Required |
| S3 | 443 | HTTPS | Object storage | Required |
| All other destinations | All | All | DENY | Default deny |

---

## 7. Bastion Host / Administrative Access

| Component | Implementation | Status | Production Requirement |
|-----------|---------------|--------|-----------------------|
| Bastion host | Not implemented | ❌ Missing | Required for admin access |
| VPN | Not implemented | ❌ Missing | Required for admin access |
| SSH access | Not configured | ❌ Missing | Key-based access only |
| Session Manager | Not implemented | ⚠️ Optional | AWS Systems Manager Session Manager |
| Jump box | Not implemented | ❌ Missing | Alternative to bastion |

---

## 8. Private Service Endpoints

| Service | Implementation | Status | Production Requirement |
|---------|---------------|--------|-----------------------|
| S3 VPC Endpoint | Not implemented | ❌ Missing | Keep S3 traffic within VPC |
| Secrets Manager VPC Endpoint | Not implemented | ❌ Missing | Keep secrets traffic within VPC |
| CloudWatch Logs VPC Endpoint | Not implemented | ❌ Missing | Keep logs within VPC |
| CloudWatch Monitoring VPC Endpoint | Not implemented | ⚠️ Optional | Keep metrics within VPC |

---

## 9. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Implement VPC with public/private subnets | Separate public (ALB) and private (API, workers, database) subnets | High |
| P0 | Configure security groups | Least privilege access for all components | High |
| P0 | Implement NACLs | Additional network layer security | Medium |
| P0 | Configure private service endpoints | S3, Secrets Manager, CloudWatch VPC endpoints | Medium |
| P1 | Implement bastion host | Secure administrative access | Medium |
| P1 | Implement WAF | Cloudflare/AWS WAF for DDoS protection | Medium |
| P2 | Implement egress controls | Default deny outbound, allow only required destinations | Medium |
| P2 | Implement network segmentation | Separate subnets for API, workers, database, storage | Low |
| P3 | Implement network monitoring | VPC flow logs, anomaly detection | Low |

---

## 10. Deliverables

1. ✅ **Network architecture diagram** — Edge, public subnet, private subnets (API, workers, database, object storage)
2. ✅ **Security group rules** — Inbound/outbound rules for all components
3. ✅ **NACL rules** — Inbound rules with default deny
4. ✅ **Egress controls** — Default deny, approved outbound destinations
5. ✅ **Bastion host architecture** — Administrative access requirements
6. ✅ **Private service endpoints** — S3, Secrets Manager, CloudWatch VPC endpoints
7. ✅ **Remediation tasks** — 10 tasks with priority and effort estimates

**Assessment: InvoiceTruth's network architecture is designed but not implemented. Production readiness requires: VPC with public/private subnets, security groups, NACLs, private service endpoints, bastion host, WAF, and egress controls.**
