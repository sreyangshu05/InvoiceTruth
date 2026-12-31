# P02-027 — Document Correction Interactions

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-027  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Document Correction Overview

P02-027 defines the document correction interaction design for InvoiceTruth — the interface for correcting OCR extraction errors and disputed document data.

---

## 2. Correction Trigger Points

| Trigger | Description | UI Treatment |
|---------|-------------|--------------|
| Low confidence | OCR confidence < 70% | Yellow warning badge on field |
| Manual review | User flags field for review | Orange border around field |
| Dispute | Customer disputes extracted value | Red border, dispute modal |
| Correction | User manually corrects field | Green success indicator |

---

## 3. Field Correction UI

| Element | Format | Example |
|---------|--------|---------|
| Original value | Strikethrough text | ~~$1,250.00~~ |
| Corrected value | Input field | $1,475.00 |
| Confidence badge | Small badge | 85% |
| Correction reason | Dropdown | OCR error, Manual entry, etc. |
| Explanation | Text area | Optional details |
| Save button | Primary button | Save correction |

---

## 4. Correction Workflow

| Step | Screen | Action |
|------|--------|--------|
| 1 | Document viewer | Click on field with low confidence |
| 2 | Correction modal | Open field correction dialog |
| 3 | Edit value | Enter correct value |
| 4 | Select reason | Choose correction reason |
| 5 | Add explanation | Optional explanation |
| 6 | Save | Submit correction |
| 7 | Confirmation | Show success message |

---

## 5. Confidence Indicators

| Range | Color | Icon | Action Required |
|-------|-------|------|-----------------|
| 90-100% | Green | Check icon | No action |
| 70-89% | Yellow | Warning icon | Review recommended |
| 0-69% | Red | Alert icon | Review required |

---

## 6. Bulk Correction

| Element | Format | Example |
|---------|--------|---------|
| Select fields | Checkboxes | Multiple fields |
| Apply reason | Dropdown | Apply same reason to all |
| Save all | Primary button | Save all corrections |

---

## 7. Correction History

| Field | Format | Example |
|-------|--------|---------|
| Original value | Text | $1,250.00 |
| Corrected value | Text | $1,475.00 |
| Corrected by | Text | John Doe |
| Corrected at | Date | Dec 15, 2026 |
| Reason | Text | OCR error |

---

## 8. Dispute Resolution UI

| Element | Format | Example |
|---------|--------|---------|
| Dispute reason | Dropdown | Incorrect amount, Wrong vendor |
| Evidence | File upload | Supporting document |
| Explanation | Text area | Why the extraction is wrong |
| Submit | Button | Submit dispute |
| Status | Badge | Pending / Resolved / Rejected |

---

## 9. Database Implementation Plan

No database changes required for correction interactions.

---

## 10. API Implementation Plan

No API changes required for correction interactions.

---

## 11. Non-negotiable constraints

1. All corrections logged with actor, timestamp, and reason
2. Original values preserved (never deleted)
3. Corrections respect tenant isolation
4. All corrections respect RBAC capabilities
5. Correction history immutable

---

## 12. Immediate Next Steps

1. Implement field correction modal
2. Create confidence indicator badges
3. Add correction history component
4. Implement dispute resolution UI
5. Add bulk correction support
6. Obtain design sign-off on correction interactions