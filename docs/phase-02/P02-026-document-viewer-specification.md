# P02-026 — Document Viewer Specification

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-026  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Document Viewer Overview

P02-026 defines the document viewer specification for InvoiceTruth — the interface for viewing uploaded documents (PDFs, images) with annotation and OCR result overlay.

---

## 2. Viewer Layout

```
┌─────────────────────────────────────────────────────────────┐
│ [Back] [Document Name] [Download] [Share] [Delete] [More]   │ ← Toolbar
├─────────────────────────────────────────────────────────────┤
│ [Zoom] [Rotate] [Fit] [OCR Toggle] [Annotations] [Fullscreen]│ ← Controls
├──────────────┬──────────────────────────────────────────────┤
│ [Thumbnails] │                                              │
│ [Page 1]     │         [Document Display Area]              │
│ [Page 2]     │                                              │
│ [Page 3]     │         [PDF rendered or image displayed]    │
│              │                                              │
│              │                                              │
├──────────────┴──────────────────────────────────────────────┤
│ [Page X of Y] [Zoom Level] [OCR Results Panel]             │ ← Footer
└─────────────────────────────────────────────────────────────┘
```

---

## 3. Toolbar Actions

| Action | Icon | Availability | Description |
|--------|------|--------------|-------------|
| Back | Arrow-left | Always | Return to library |
| Download | Download | Always | Download original file |
| Share | Share | Always | Share document link |
| Delete | Trash-2 | Owner/Admin | Delete document |
| More | More-horizontal | Always | Additional actions |

---

## 4. Viewer Controls

| Control | Type | Options | Description |
|---------|------|---------|-------------|
| Zoom | Dropdown | 50%, 75%, 100%, 125%, 150%, 200% | Adjust zoom level |
| Rotate | Button | 90° increments | Rotate document |
| Fit | Button | Fit width, Fit page | Fit to viewport |
| OCR toggle | Toggle | On/Off | Show/hide OCR overlay |
| Annotations | Button | Add, view, edit | Document annotations |
| Fullscreen | Button | Toggle | Fullscreen view |

---

## 5. Document Types Supported

| Type | Extension | Viewer | Max Pages |
|------|-----------|--------|-----------|
| PDF | .pdf | PDF.js viewer | Unlimited |
| JPEG | .jpg, .jpeg | Image viewer | 1 page |
| PNG | .png | Image viewer | 1 page |
| TIFF | .tiff | Image viewer | Multi-page |
| WebP | .webp | Image viewer | 1 page |

---

## 6. OCR Results Overlay

| Element | Format | Example |
|---------|--------|---------|
| Highlighted text | Yellow background | Extracted text highlighted |
| Confidence score | Small badge | 94% |
| Field label | Small text | "Invoice #" |
| Editable field | Input | User can correct OCR |
| Confidence indicator | Color coding | Green > 90%, Yellow 70-90%, Red < 70% |

---

## 7. Thumbnail Panel

| Property | Value |
|----------|-------|
| Width | 80px |
| Thumbnail size | 60×60px |
| Active state | Blue border |
| Page number | Below thumbnail |
| Navigation | Click to jump to page |

---

## 8. Page Navigation

| Control | Behavior |
|---------|----------|
| Thumbnail click | Jump to that page |
| Keyboard arrow keys | Previous/next page |
| Space bar | Next page |
| Page input | Jump to specific page |
| Prev/Next buttons | Navigate one page at a time |

---

## 9. Annotation System

| Type | Icon | Color | Description |
|------|------|-------|-------------|
| Highlight | Marker | Yellow | Highlight text |
| Comment | Speech bubble | Blue | Add comment |
| Underline | Line | Green | Underline text |
| Strikethrough | Line | Red | Mark for deletion |
| Shape | Square | Purple | Draw shape |

---

## 10. Database Implementation Plan

No database changes required for document viewer specification.

---

## 11. API Implementation Plan

No API changes required for document viewer specification.

---

## 12. Non-negotiable constraints

1. Document viewer respects tenant isolation
2. All annotations scoped to document and organization
3. PDF rendering client-side (no server-side rendering required)
4. OCR overlay accurate and editable
5. All viewer controls keyboard accessible

---

## 13. Immediate Next Steps

1. Implement PDF viewer component
2. Create image viewer component
3. Add thumbnail panel
4. Implement OCR results overlay
5. Add annotation system
6. Obtain design sign-off on document viewer