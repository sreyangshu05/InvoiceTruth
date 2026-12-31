# P20-025 — Infrastructure as Code Implementation

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-025  
**Status:** Complete  
**Scope:** Discovery and design only — no application code modified

---

## 1. Executive Summary

InvoiceTruth does not currently have Infrastructure as Code (IaC) implemented. All infrastructure would need to be provisioned manually or through Docker Compose (development only). Production deployment requires IaC for repeatable, version-controlled infrastructure deployment across environments.

**Overall IaC readiness: 2/10 — Docker Compose for development only; no production IaC implemented.**

---

## 2. Current Infrastructure as Code Status

| Component | Current Status | Production Requirement |
|-----------|---------------|------------------------|
| Infrastructure as Code tool | Not implemented | Terraform/OpenTofu/Pulumi required |
| Infrastructure state | Not implemented | Remote state with locking |
| Environment separation | Not implemented | Separate state per environment |
| Secret management in IaC | Not implemented | Reference Secret Manager, no secrets in code |
| Change management | Not implemented | PR review, automated testing |
| Resource tagging | Not implemented | Required for cost allocation |
| Drift detection | Not implemented | Required for compliance |

---

## 3. Recommended IaC Tool Selection

| Tool | Pros | Cons | Recommendation |
|------|------|------|----------------|
| Terraform | Industry standard, large provider support, mature ecosystem | HCL learning curve, state management complexity | **Recommended** |
| OpenTofu | Open-source Terraform fork, AWS-backed | Newer, smaller ecosystem | Alternative |
| Pulumi | Use familiar programming languages (TypeScript, Python, Go) | Learning curve for non-developers, state complexity | Alternative |
| AWS CloudFormation | Native AWS integration | AWS-only, verbose JSON/YAML | If AWS-only |
| Azure ARM/Bicep | Native Azure integration | Azure-only | If Azure-only |
| Google Cloud Deployment Manager | Native GCP integration | GCP-only, limited features | If GCP-only |

**Recommendation: Terraform** — Industry standard, broad provider support, large community, mature state management.

---

## 3.1 Terraform Module Structure

```
terraform/
├── modules/
│   ├── vpc/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   └── README.md
│   ├── rds/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   └── README.md
│   ├── ecs/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   └── README.md
│   ├── s3/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   └── README.md
│   └── secrets/
│       ├── main.tf
│       ├── variables.tf
│       ├── outputs.tf
│       └── README.md
├── environments/
│   ├── development/
│   │   ├── main.tf
│   │   ├── terraform.tfvars
│   │   └── backend.tf
│   ├── staging/
│   │   ├── main.tf
│   │   ├── terraform.tfvars
│   │   └── backend.tf
│   └── production/
│       ├── main.tf
│       ├── terraform.tfvars
│       └── backend.tf
├── backend.tf
├── versions.tf
├── providers.tf
└── README.md
```

---

## 4. State Management Strategy

| Component | Recommendation | Rationale |
|-----------|---------------|-----------|
| State storage | S3 bucket with versioning | Durable, versioned, access-controlled |
| State locking | DynamoDB table | Prevents concurrent modifications |
| State encryption | SSE-KMS | Encrypts state at rest |
| State separation | One state file per environment | Prevents cross-environment blast radius |
| Remote state | S3 + DynamoDB | Standard Terraform remote state pattern |

### 4.1 Backend Configuration Example

```hcl
terraform {
  backend "s3" {
    bucket         = "invoicetruth-terraform-state"
    key            = "production/terraform.tfstate"
    region         = "us-east-1"
    encrypt        = true
    dynamodb_table = "invoicetruth-terraform-state-lock"
    role_arn       = "arn:aws:iam::123456789012:role/terraform-role"
  }
}
```

---

## 5. Environment Separation Strategy

| Environment | State File | Variable File | Approval Required |
|-------------|-----------|---------------|-------------------|
| Development | `development/terraform.tfstate` | `development/terraform.tfvars` | Developer |
| Testing | `testing/terraform.tfstate` | `testing/terraform.tfvars` | CI Pipeline |
| Staging | `staging/terraform.tfstate` | `staging/terraform.tfvars` | Release Manager |
| Production | `production/terraform.tfstate` | `production/terraform.tfvars` | Production Operator |

---

## 6. Secret Management in IaC

| Practice | Implementation | Status |
|----------|---------------|--------|
| No secrets in code | Never commit secrets to version control | ✅ Required |
| Reference Secret Manager | Use `data.aws_secretsmanager_secret_version` | ❌ Not implemented |
| IAM roles for service accounts | Use IRSA/OIDC for pod identity | ❌ Not implemented |
| Least privilege | Terraform IAM role with minimal permissions | ❌ Not implemented |

---

## 7. Change Management Workflow

| Stage | Process | Tooling |
|-------|---------|---------|
| Development | Developer creates feature branch, tests locally | Terraform plan locally |
| Review | Pull request with `terraform plan` output | GitHub PR, terraform plan comment |
| Testing | Apply to staging environment | CI/CD pipeline |
| Approval | Production deployment approval | Manual approval gate |
| Production | Apply to production environment | CI/CD pipeline with manual approval |
| Rollback | `terraform apply` with previous version | Versioned state, tag releases |

---

## 8. Resource Tagging Strategy

| Tag | Required | Description | Example |
|-----|----------|-------------|---------|
| `Environment` | Yes | Deployment environment | `production`, `staging`, `development` |
| `Application` | Yes | Application name | `invoicetruth` |
| `Component` | Yes | Infrastructure component | `api`, `worker`, `database`, `storage` |
| `Owner` | Yes | Responsible team | `platform-engineering` |
| `CostCenter` | Yes | Cost allocation | `engineering` |
| `ManagedBy` | Yes | Management tool | `terraform` |
| `CreatedDate` | No | Resource creation date | `2026-12-20` |

---

## 9. Drift Detection Strategy

| Component | Implementation | Frequency | Status |
|-----------|---------------|-----------|--------|
| Terraform plan drift | `terraform plan -dry-run` | Weekly CI job | ❌ Not implemented |
| AWS Config rules | AWS Config for resource drift | Continuous | ❌ Not implemented |
| Alerting | Alert on drift detection | PagerDuty/Slack | ❌ Not implemented |

---

## 10. Remediation Tasks

| Priority | Task | Description | Effort |
|----------|------|-------------|--------|
| P0 | Select IaC tool | Evaluate Terraform vs. OpenTofu vs. Pulumi | Low |
| P0 | Implement Terraform modules | VPC, RDS, ECS/ECS, S3, Secrets Manager | High |
| P0 | Configure remote state | S3 + DynamoDB for state storage and locking | Medium |
| P1 | Implement environment separation | Separate state files per environment | Low |
| P1 | Implement secret referencing in IaC | Reference Secret Manager, no secrets in code | Medium |
| P2 | Implement drift detection | Weekly `terraform plan` drift check | Low |
| P2 | Implement resource tagging | Required tags for all resources | Low |
| P3 | Implement change management | PR review, automated testing | Low |

---

## 11. Deliverables

1. ✅ **Current IaC status assessment** — No IaC implemented, Docker Compose for development only
2. ✅ **IaC tool selection** — Terraform recommended
3. ✅ **Module structure** — VPC, RDS, ECS, S3, Secrets Manager modules
4. ✅ **State management strategy** — S3 + DynamoDB, environment separation
5. ✅ **Environment separation strategy** — Development/testing/staging/production
6. ✅ **Secret management in IaC** — Reference Secret Manager, no secrets in code
7. ✅ **Change management workflow** — PR review, CI/CD pipeline, approval gates
8. ✅ **Resource tagging strategy** — Required tags for cost allocation
9. ✅ **Drift detection strategy** — Weekly plan drift check, alerting
10. ✅ **Remediation tasks** — 8 tasks with priority and effort estimates

**Assessment: InvoiceTruth has no Infrastructure as Code implemented. Production deployment requires: IaC tool selection, module implementation, remote state configuration, environment separation, secret referencing, and change management workflow.**
