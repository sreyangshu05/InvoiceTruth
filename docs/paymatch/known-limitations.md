# PayMatch Known Limitations

## Overview

Current known limitations and resolved items for **Phase 11 (PayMatch)** as of **2026-12-29**.

## Resolved Since Initial Completion Report

| Item | Previous Status | Current Status (2026-12-29) |
| :--- | :--- | :--- |
| **Financial integrity tests** | Noted as `5/14` passing | ✅ All **14/14** tests passing (`42/42` across PayMatch suites) |
| **Frontend workspaces (`P11-032`–`P11-035`)** | Listed as "not implemented" | ✅ 11 files present in `apps/web/src/pages/paymatch/` |
| **Prometheus metrics (`P11-040`)** | Listed as "to be implemented" | ✅ Implemented in `backend/src/invoicetruth/paymatch/metrics.py` (`PAYMATCH_REGISTRY`) |
| **Documentation gaps** | Missing `data-model.md`, `testing-report.md`, `deployment-guide.md`, `known-limitations.md`, and `docs/phase-11/` index | ✅ All created and cross-linked |

## Remaining External / Operational Limitations

| Limitation | Impact | Mitigation / Next Step |
| :--- | :--- | :--- |
| **External FX rate provider** | Automated live FX feeds (ECB/Fixer) depend on external provider credentials | Manual FX rates supported; configure provider adapter per environment |
| **Cross-environment EntityLink sync** | Requires live EntityLink service and canonical supplier merge events | Contract defined; `propagate_supplier_merge()` helper available in `entitylink/pipeline/propagation.py` |
| **Formal human sign-offs** | Signature lines in `paymatch-phase-completion-report.md` require human stakeholders | Complete Principal Architect / Security / QA / Product sign-off before production release |

*Last Updated: 2026-12-29*
