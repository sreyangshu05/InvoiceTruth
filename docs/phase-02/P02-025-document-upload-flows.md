# P02-025 — Document Upload Flows

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-025  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Document Upload Overview

P02-025 defines the document upload flows for InvoiceTruth — the complete user journey from file selection to processing completion.

---

## 2. Single File Upload Flow

| Step | Screen | User Action | System Response |
|------|--------|-------------|-----------------|
| 1 | Upload page | Click "Upload" or drag file | File selector opens |
| 2 | File selection | Select file(s) | File(s) added to upload queue |
| 3 | Upload queue | Review files, click "Upload" | Upload begins |
| 4 | Upload progress | Wait | Progress bar per file |
| 5 | Processing | Wait | "Processing..." status |
| 6 | Complete | View results | Document listed in library |

---

## 3. Drag & Drop Upload Flow

| Step | Screen | User Action | System Response |
|------|--------|-------------|-----------------|
| 1 | Any page | Drag file to drop zone | Drop zone highlights |
| 2 | Drop file | Release mouse | File added to upload queue |
| 3 | Upload queue | Click "Upload" | Upload begins |
| 4-6 | Same as single file | — | — |

---

## 4. Bulk Upload Flow

| Step | Screen | User Action | System Response |
|------|--------|-------------|-----------------|
| 1 | Upload page | Select multiple files | All files added to queue |
| 2 | Upload queue | Review file list, click "Upload all" | Parallel uploads begin |
| 3 | Upload progress | Wait | Progress bar per file + overall progress |
| 4 | Processing | Wait | "Processing..." per document |
| 5 | Complete | View results | All documents in library |

---

## 5. Upload States

| State | Visual | Description |
|-------|--------|-------------|
| Idle | Empty drop zone | No files selected |
| Selected | Files in queue | Files ready to upload |
| Uploading | Progress bar | File being uploaded |
| Processing | Spinner | OCR/extraction running |
| Completed | Check icon | Document ready |
| Error | Alert icon | Upload or processing failed |

---

## 6. Error Handling

| Error | UI Treatment | User Action |
|-------|--------------|-------------|
| File too large | Error banner, red border | Remove file, select smaller file |
| Invalid file type | Error banner, red border | Select supported file type |
| Upload failed | Retry button | Click retry |
| Processing failed | Reprocess button | Click reprocess |
| Network lost | Offline indicator | Reconnect, retry upload |

---

## 7. Upload Queue UI

| Field | Format | Example |
|-------|--------|---------|
| File name | Text | invoice.pdf |
| File size | Size | 2.4 MB |
| File type | Badge | PDF |
| Progress | Progress bar | 45% |
| Status | Badge | Uploading / Processing / Complete / Error |
| Action | Button | Cancel / Retry |

---

## 8. Processing Pipeline

| Stage | Description | User Visible |
|-------|-------------|--------------|
| Upload | File sent to server | Upload progress |
| Storage | File stored in object storage | Not visible |
| OCR | Text extracted from document | "Processing..." |
| Extraction | Key fields identified | "Processing..." |
| Matching | Document matched to records | "Processing..." |
| Complete | Document available | Check icon |

---

## 9. Notifications

| Trigger | Channel | Message |
|---------|---------|---------|
| Upload complete | In-app toast | "invoice.pdf uploaded successfully" |
| Processing complete | In-app toast | "OCR processing complete for invoice.pdf" |
| Processing error | In-app toast + email | "Processing failed for invoice.pdf" |
| Bulk upload complete | In-app toast | "5 documents uploaded successfully" |

---

## 10. Database Implementation Plan

No database changes required for upload flows.

---

## 11. API Implementation Plan

No API changes required for upload flows.

---

## 12. Non-negotiable constraints

1. All uploads scoped to current organization
2. File size limits enforced server-side
3. File type validation server-side
4. Virus scanning planned for future phase
5. No sensitive data in file names exposed without authorization

---

## 13. Immediate Next Steps

1. Implement drag & drop upload zone
2. Create upload queue component
3. Add progress tracking
4. Implement error handling
5. Add notification system
6. Obtain design sign-off on upload flows