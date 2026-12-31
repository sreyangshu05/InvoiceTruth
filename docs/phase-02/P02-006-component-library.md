# P02-006 — Component Library & Variants

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-006  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Component Library Overview

P02-006 defines the reusable component library for InvoiceTruth, including all base components, their variants, states, and usage guidelines.

---

## 2. Component Inventory

### 2.1 Form Components

| Component | Variants | States | Usage |
|-----------|----------|--------|-------|
| Button | Primary, Secondary, Ghost, Danger, Link | Default, Hover, Active, Disabled, Loading | All actions |
| Input | Text, Email, Password, Number, Currency | Default, Focus, Error, Disabled | Form fields |
| Select | Default, Searchable, Multi-select | Default, Focus, Error, Disabled | Dropdown selection |
| Checkbox | Default, Indeterminate | Default, Checked, Error, Disabled | Boolean selection |
| Radio | Default, Card | Default, Selected, Error, Disabled | Single selection |
| Switch | Default | Default, On, Off, Disabled | Toggle settings |
| Textarea | Default, Resizable | Default, Focus, Error, Disabled | Multi-line input |
| File Upload | Default, Drag-drop | Default, Uploading, Error, Success | File attachments |
| Date Picker | Default, Range | Default, Focus, Error, Disabled | Date selection |

### 2.2 Display Components

| Component | Variants | States | Usage |
|-----------|----------|--------|-------|
| Card | Default, Elevated, Outline, Interactive | Default, Hover, Active, Disabled | Content containers |
| Badge | Success, Warning, Error, Info, Neutral | Default | Status indicators |
| Avatar | Default, Initials, Image | Default, Online, Offline | User representation |
| Tag | Default, Removable | Default, Hover, Removed | Categorization |
| Alert | Info, Success, Warning, Error | Default, Dismissible | System messages |
| Tooltip | Default | Default, Hover, Focus | Contextual help |
| Popover | Default | Default, Open, Closed | Additional content |
| Modal | Default, Full-screen | Default, Open, Closing, Closed | Focused interactions |

### 2.3 Navigation Components

| Component | Variants | States | Usage |
|-----------|----------|--------|-------|
| Navbar | Default, Scrolled, Transparent | Default, Active | Top navigation |
| Sidebar | Default, Collapsed, Fixed | Default, Expanded, Collapsed | Side navigation |
| Breadcrumb | Default, Compact | Default, Active | Page hierarchy |
| Tabs | Default, Underline, Pills | Default, Active, Disabled | Content switching |
| Pagination | Default, Compact | Default, Active, Disabled | List navigation |
| Menu | Dropdown, Context | Default, Open, Closed | Action menus |
| Link | Default, External, Button-like | Default, Hover, Visited | Navigation links |

### 2.4 Data Components

| Component | Variants | States | Usage |
|-----------|----------|--------|-------|
| Table | Default, Compact, Striped | Default, Sorting, Filtering, Empty | Data lists |
| List | Default, Striped, Interactive | Default, Hover, Selected, Empty | Item lists |
| Stat Card | Default, With Trend, With Chart | Default | Key metrics |
| Progress Bar | Default, Striped | Default, Indeterminate, Determinate | Progress indication |
| Skeleton | Text, Avatar, Button, Card | Default | Loading states |
| Empty State | Default, With Action, With Illustration | Default | No data states |

---

## 3. Component States

| State | Visual Treatment | Usage |
|-------|------------------|-------|
| Default | Normal appearance | Standard state |
| Hover | Slight color change, cursor pointer | Mouse over |
| Active | Pressed appearance | Click/press |
| Focus | Ring outline, border color | Keyboard navigation |
| Disabled | Grayed out, no interaction | Unavailable state |
| Loading | Spinner, skeleton, or pulse | Asynchronous operation |
| Error | Red border, error icon | Validation failure |
| Success | Green border, success icon | Successful operation |

---

## 4. Component Composition Guidelines

| Rule | Description |
|------|-------------|
| Single responsibility | Each component does one thing well |
| Composability | Components can be nested and combined |
| Configurability | Variants controlled via props, not hardcoded |
| Accessibility | ARIA attributes, keyboard support, focus management |
| Consistency | Same component behaves identically everywhere |

---

## 5. Database Implementation Plan

No database changes required for component library.

---

## 6. API Implementation Plan

No API changes required for component library.

---

## 7. Non-negotiable constraints

1. All components must be accessible (WCAG 2.2 AA)
2. All components support dark mode preparation
3. All components use design tokens (no hardcoded values)
4. All components have documented variants and states
5. All components include loading, error, and empty states

---

## 8. Immediate Next Steps

1. Implement base component library in React
2. Create component storybook documentation
3. Add unit tests for all components
4. Implement accessibility testing for all components
5. Obtain design sign-off on component library