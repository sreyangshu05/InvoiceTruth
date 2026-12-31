# InvoiceTruth Icon Inventory

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-013 - Iconography & Illustration System  
**Status:** Proposed mappings; validate names against the pinned Lucide version before implementation  
**Date:** 2026-12-01

## 1. Usage rules

The following inventory maps a semantic role to one Lucide icon candidate. Use consistent meanings across all modules. Most listed examples are decorative because their visible label supplies the name; icon-only actions use the accessible-name pattern in the final column. Library names must be confirmed against the version selected for implementation.

## 2. Global and navigation icons

| Semantic role | Candidate icon | Visible label/context | Accessible behavior |
|---|---|---|---|
| Overview/dashboard | `LayoutDashboard` | Overview | Decorative when the text label is adjacent |
| Documents | `Files` | Documents | Decorative when labeled |
| Purchasing | `ShoppingCart` | Purchasing | Decorative when labeled; does not imply checkout/payment |
| Deliveries | `Truck` | Deliveries | Decorative when labeled; does not imply receipt was verified |
| Payment evidence/bank imports | `Landmark` | Payments | Decorative when labeled; no implication that InvoiceTruth executes payments |
| Reconciliation | `GitCompareArrows` | Reconciliation | Decorative when labeled; not a guaranteed match |
| Exceptions | `CircleAlert` | Exceptions | Decorative when labeled; not a fraud allegation |
| Tasks/approvals | `ListChecks` | Tasks | Decorative when labeled; task icon does not grant approval authority |
| Reports and audit | `ScrollText` | Reports & Audit | Decorative when labeled |
| Settings | `Settings` | Settings | Decorative when labeled |
| Notifications | `Bell` | Notifications | Accessible name includes unread count when count conveys relevant information |
| Profile | `CircleUserRound` | Profile/account | Decorative when a visible name/menu label is present |
| Help | `CircleHelp` | Help | Decorative when labeled; icon-only label “Open help” |
| Search | `Search` | Search field or Search | Field keeps a persistent accessible label |
| Organization switcher | `Building2` | Organization name | Decorative; control name includes “Switch organization” |
| Mobile navigation | `Menu` | Menu | Icon-only button: “Open navigation menu”; expose expanded state |

## 3. Common actions

| Action meaning | Candidate icon | Required label/accessibility |
|---|---|---|
| Create/add record | `Plus` | Visible verb such as “Add supplier”; name identifies the object |
| Upload file/document | `Upload` | “Upload document”; do not use for CSV import unless labeled “Import” |
| Import records | `FileInput` | “Import bank statement” / exact import target |
| Export/download | `Download` | “Download [report/document]”; disclose file type where useful |
| Edit | `Pencil` | “Edit [record]” |
| Delete | `Trash2` | Visible “Delete” wording and confirmation of target/effect |
| Search | `Search` | Search field has label and scope |
| Filter | `ListFilter` | “Filter [records]”; expose active filter count/state in text |
| Sort | `ArrowUpDown` | Accessible sort state on the column header; icon alone is insufficient |
| More record actions | `MoreHorizontal` | “More actions for [record]” |
| Close/dismiss/cancel | `X` | “Close [dialog/panel]” or “Cancel [operation]”; do not label only “X” |
| Confirm/accept | `Check` | Pair with “Confirm”, “Save” or exact action; not a generic status |
| Reject/decline | None by default | Use visible “Reject”/“Decline” text and consequence context; avoid reusing failure-status iconography |
| Copy identifier | `Copy` | “Copy invoice number” / exact value context; announce completion |
| Open external resource | `ExternalLink` | Name destination/purpose; indicate new-window behavior if used |
| Link records | `Link2` | “Link [record]”; must not imply it is verified |
| Remove link | `Unlink` | “Remove link between [records]” |
| Refresh/retry | `RefreshCw` | “Refresh status” or “Retry [operation]”; safe retry policy required |
| View/preview | `Eye` | “View [document/record]”; authorization remains required |
| Zoom in/out | `ZoomIn` / `ZoomOut` | Accessible name includes operation; show current zoom as text |
| Previous/next | `ChevronLeft` / `ChevronRight` | Include page/step destination, e.g. “Next page” |
| Calendar/date range | `CalendarDays` | Keep selected date/range in text and programmatic value |
| Print | `Printer` | “Print [document/report]” |

Consequential actions should have visible text. Do not replace required confirmation, target identification, reason or resulting-state feedback with iconography.

## 4. Financial and workflow status icons

| Status | Candidate icon | Visible label | Meaning boundary |
|---|---|---|---|
| Draft | `FilePenLine` | Draft | Not submitted; not an error |
| Processing | `LoaderCircle` | Processing | Active work; only animate while truly active |
| Matched | `Link2` | Matched | Association exists; not verified, approved or paid |
| Partially matched | `CircleDot` | Partially matched | Some coverage; show outstanding scope/count |
| Unmatched | `Unlink` | Unmatched | No association; not failed or fraudulent |
| Verified | `BadgeCheck` | Verified | Name exactly what evidence/record was verified |
| Pending review | `Clock3` | Pending review | Human action remains |
| Disputed | `MessageSquareWarning` | Disputed | Contested; no implication of wrongdoing |
| Failed | `CircleX` | Failed | Defined operation failed; give reason/recovery path |
| Settled | `ReceiptText` | Settled | Use only with authoritative settlement evidence |
| Read-only/restricted | `LockKeyhole` | Read-only / Restricted | Describe scope; does not reveal sensitive reason |

Status icon is decorative when the status label is adjacent (`aria-hidden="true"`). Use the same candidate wherever the exact same status appears. For different states, do not collapse into one generic checkmark or warning triangle.

## 5. Document and file-type icons

| Type/context | Candidate icon | User-facing label | Constraint |
|---|---|---|---|
| Generic document | `FileText` | Document / actual type | Default when no reliable file type is available |
| PDF | `FileText` | PDF | Do not imply the file has been scanned or accepted |
| Spreadsheet / CSV | `FileSpreadsheet` | CSV / Spreadsheet | Import workflow and validation state remain separate |
| Image | `FileImage` | Image | Preview is subject to upload/security policy |
| Archive | `FileArchive` | Archive | Never suggest archive contents are trusted |
| Unknown/unsupported | `FileQuestion` | Unknown file type / Unsupported | Provide text reason and supported formats |
| Source version/history | `Files` | Versions | Show version number/date as text |
| OCR/extraction | `ScanText` | Extracted text / OCR review | Does not imply accuracy; show confidence/review state separately |
| Attachment/evidence | `Paperclip` | Attachment / Evidence | Identify linked source and provenance in text |

Determine type from validated server-side metadata, not just a user-provided extension. The file icon cannot indicate malware scan success, authenticity, OCR confidence or legal validity.

## 6. Accessibility patterns

| Pattern | Required treatment |
|---|---|
| Icon + visible text | Hide the redundant SVG from assistive technology; text remains the accessible name |
| Icon-only button | Add a specific accessible name and keyboard focus; include object identity for repeated row actions |
| Status icon | Visible status text is required; icon is supplementary and hidden from the name |
| Decorative icon/illustration | `aria-hidden="true"` and not focusable |
| Unread count | Expose a meaningful label such as “Notifications, 3 unread” |
| Loading | Visible “Processing” text and an appropriate live announcement; avoid repeating announcements |
| Missing icon asset | Preserve visible label; for icon-only action show text fallback or omit the action |

## 7. Related documents

- [Iconography System](./iconography-system.md)
- [Illustration Guidelines](./illustration-guidelines.md)
- [Status Colour Map](./status-colour-map.md)

