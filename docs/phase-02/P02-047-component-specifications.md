# P02-047 — Component Specifications

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-047  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Component Specifications Overview

P02-047 defines the detailed specifications for all components in the InvoiceTruth design system — props, variants, states, and implementation details.

---

## 2. Button Component

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| variant | 'primary' \| 'secondary' \| 'ghost' \| 'danger' \| 'link' | 'primary' | Button style |
| size | 'sm' \| 'md' \| 'lg' | 'md' | Button size |
| disabled | boolean | false | Disabled state |
| loading | boolean | false | Loading spinner |
| fullWidth | boolean | false | Full width |
| icon | ReactNode | undefined | Leading icon |
| onClick | function | undefined | Click handler |

### 2.1 Variants

| Variant | Background | Text | Border | Usage |
|---------|-----------|------|--------|-------|
| Primary | --color-primary | #ffffff | none | Primary actions |
| Secondary | transparent | --color-secondary | --color-border | Secondary actions |
| Ghost | transparent | --color-text-secondary | none | Tertiary actions |
| Danger | --color-error | #ffffff | none | Destructive actions |
| Link | transparent | --color-accent | none | Text links |

### 2.2 States

| State | Visual Change |
|-------|---------------|
| Default | Normal appearance |
| Hover | Slight background darkening |
| Active | Slight background darkening |
| Focus | Ring outline (--color-accent) |
| Disabled | --color-slate-200 background, --color-slate-400 text |
| Loading | Spinner replaces text |

---

## 3. Input Component

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| type | string | 'text' | Input type |
| label | string | undefined | Field label |
| value | string | undefined | Input value |
| placeholder | string | undefined | Placeholder text |
| error | string | undefined | Error message |
| disabled | boolean | false | Disabled state |
| required | boolean | false | Required field |
| onChange | function | undefined | Change handler |

### 3.1 States

| State | Border | Background | Text |
|-------|--------|------------|------|
| Default | --color-border | #ffffff | --color-text-primary |
| Focus | --color-accent | #ffffff | --color-text-primary |
| Error | --color-error | #ffffff | --color-text-primary |
| Disabled | --color-slate-200 | --color-slate-50 | --color-slate-400 |

---

## 4. Card Component

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| variant | 'default' \| 'elevated' \| 'outline' | 'default' | Card style |
| padding | 'none' \| 'sm' \| 'md' \| 'lg' | 'md' | Internal padding |
| children | ReactNode | undefined | Card content |

### 4.1 Variants

| Variant | Border | Shadow | Background |
|---------|--------|--------|------------|
| Default | --color-border | none | --color-surface |
| Elevated | none | --shadow-md | #ffffff |
| Outline | --color-border | none | #ffffff |

---

## 5. Badge Component

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| variant | 'success' \| 'warning' \| 'error' \| 'info' \| 'neutral' | 'neutral' | Badge style |
| size | 'sm' \| 'md' | 'md' | Badge size |
| children | ReactNode | undefined | Badge text |

### 5.1 Variants

| Variant | Background | Text | Usage |
|---------|-----------|------|-------|
| Success | --color-success-100 | --color-success-700 | Success states |
| Warning | --color-warning-100 | --color-warning-700 | Warning states |
| Error | --color-error-100 | --color-error-700 | Error states |
| Info | --color-info-100 | --color-info-700 | Informational states |
| Neutral | --color-slate-100 | --color-slate-700 | Neutral states |

---

## 6. Modal Component

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| open | boolean | false | Modal visibility |
| title | string | undefined | Modal title |
| description | string | undefined | Modal description |
| onClose | function | undefined | Close handler |
| children | ReactNode | undefined | Modal content |
| size | 'sm' \| 'md' \| 'lg' \| 'full' | 'md' | Modal size |

### 6.1 States

| State | Animation | Duration |
|-------|-----------|----------|
| Closed | Hidden | — |
| Opening | Fade in + slide up | 200ms |
| Open | Visible | — |
| Closing | Fade out + slide down | 150ms |

---

## 7. Table Component

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| data | any[] | undefined | Table data |
| columns | ColumnDef[] | undefined | Column definitions |
| sortable | boolean | true | Enable sorting |
| filterable | boolean | true | Enable filtering |
| pagination | boolean | true | Enable pagination |
| pageSize | number | 10 | Items per page |
| onRowClick | function | undefined | Row click handler |

---

## 8. Alert Component

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| variant | 'info' \| 'success' \| 'warning' \| 'error' | 'info' | Alert style |
| dismissible | boolean | false | Can be dismissed |
| onDismiss | function | undefined | Dismiss handler |
| title | string | undefined | Alert title |
| children | ReactNode | undefined | Alert content |

---

## 9. Database Implementation Plan

No database changes required for component specifications.

---

## 10. API Implementation Plan

No API changes required for component specifications.

---

## 11. Non-negotiable constraints

1. All components must be accessible (WCAG 2.2 AA)
2. All components must support TypeScript
3. All components must have documented variants and states
4. All components must have unit tests
5. All components must have Storybook stories

---

## 12. Immediate Next Steps

1. Implement all components per specifications
2. Create Storybook stories for each component
3. Add unit tests for all components
4. Add accessibility tests for all components
5. Obtain design sign-off on component specifications