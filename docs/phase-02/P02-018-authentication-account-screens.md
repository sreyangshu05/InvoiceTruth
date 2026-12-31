# P02-018 — Authentication & Account Screens

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-018  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Authentication Screens Overview

P02-018 defines the authentication and account management screens for InvoiceTruth, including login, registration, password reset, OIDC/SSO, and account settings.

---

## 2. Login Screen Layout

```
┌─────────────────────────────────────┐
│         [InvoiceTruth Logo]         │
│                                     │
│     Welcome back to InvoiceTruth    │
│                                     │
│  ┌─────────────────────────────┐   │
│  │ Email                       │   │
│  │ [________________________]  │   │
│  │                             │   │
│  │ Password                    │   │
│  │ [________________________] [👁]│   │
│  │                             │   │
│  │ [ ] Remember me     Forgot password? │   │
│  │                             │   │
│  │      [ Sign In ]            │   │
│  │                             │   │
│  │ ─────────────────────────   │   │
│  │  Or sign in with:           │   │
│  │  [Google] [Microsoft] [Okta]  │   │
│  │                             │   │
│  │ Don't have an account?      │   │
│  │     [Create account]        │   │
│  └─────────────────────────────┘   │
└─────────────────────────────────────┘
```

---

## 3. Registration Screen Layout

```
┌─────────────────────────────────────┐
│         [InvoiceTruth Logo]         │
│                                     │
│     Create your InvoiceTruth        │
│         account                     │
│                                     │
│  ┌─────────────────────────────┐   │
│  │ Full name                   │   │
│  │ [________________________]  │   │
│  │                             │   │
│  │ Work email                  │   │
│  │ [________________________]  │   │
│  │                             │   │
│  │ Password                    │   │
│  │ [________________________] [👁]│   │
│  │                             │   │
│  │ Confirm password            │   │
│  │ [________________________] [👁]│   │
│  │                             │   │
│  │ Organization name           │   │
│  │ [________________________]  │   │
│  │                             │   │
│  │      [ Create Account ]     │   │
│  │                             │   │
│  │ ─────────────────────────   │   │
│  │ Already have an account?    │   │
│  │     [Sign in]               │   │
│  └─────────────────────────────┘   │
└─────────────────────────────────────┘
```

---

## 4. Password Reset Screen Layout

```
┌─────────────────────────────────────┐
│         [InvoiceTruth Logo]         │
│                                     │
│     Reset your password             │
│                                     │
│  We'll send a reset link to your    │
│  email address.                     │
│                                     │
│  ┌─────────────────────────────┐   │
│  │ Email                       │   │
│  │ [________________________]  │   │
│  │                             │   │
│  │      [ Send Reset Link ]    │   │
│  │                             │   │
│  │ ─────────────────────────   │   │
│  │ Remember your password?     │   │
│  │     [Back to sign in]       │   │
│  └─────────────────────────────┘   │
└─────────────────────────────────────┘
```

---

## 5. Password Reset Confirmation Screen Layout

```
┌─────────────────────────────────────┐
│         [InvoiceTruth Logo]         │
│                                     │
│     Create a new password           │
│                                     │
│  ┌─────────────────────────────┐   │
│  │ New password                │   │
│  │ [________________________] [👁]│   │
│  │                             │   │
│  │ Confirm new password        │   │
│  │ [________________________] [👁]│   │
│  │                             │   │
│  │      [ Reset Password ]     │   │
│  │                             │   │
│  └─────────────────────────────┘   │
└─────────────────────────────────────┘
```

---

## 6. OIDC / SSO Authentication Flow

| Step | Screen | Action |
|------|--------|--------|
| 1 | Login | User clicks "Sign in with SSO" |
| 2 | Provider selection | User selects provider (Google, Microsoft, Okta) |
| 3 | Provider auth | Redirect to provider authentication page |
| 4 | Provider callback | Return to InvoiceTruth with auth code |
| 5 | Account linking | Link to existing account or create new |
| 6 | Dashboard | Redirect to application dashboard |

---

## 7. Account Settings Layout

### 7.1 Profile Settings

| Section | Fields | Actions |
|---------|--------|---------|
| Profile | Profile picture, full name, email | Upload, Save |
| Contact | Phone, timezone, language | Save |
| Security | Current password, new password, 2FA | Change password, Enable 2FA |

### 7.2 Notification Settings

| Category | Options | Default |
|----------|---------|---------|
| Email | Invoices, payments, alerts, marketing | On, On, On, Off |
| Push | Invoice reminders, payment failures | On, On |
| SMS | Payment failures, security alerts | Off, On |

---

## 8. Form States

| State | Visual Treatment | Usage |
|-------|------------------|-------|
| Default | Normal appearance | Standard input |
| Focus | Ring outline, border accent | Active input |
| Error | Red border, error icon, message | Validation error |
| Success | Green border, success icon | Valid input |
| Disabled | Grayed out, cursor not-allowed | Unavailable input |
| Loading | Spinner inside button | Async operation |

---

## 9. Error Messages

| Scenario | Message | Tone |
|----------|---------|------|
| Invalid email | "Please enter a valid email address" | Helpful |
| Weak password | "Password must be at least 12 characters" | Instructional |
| Password mismatch | "Passwords do not match" | Clear |
| Account not found | "No account found with this email" | Neutral (security) |
| Invalid credentials | "Invalid email or password" | Neutral (security) |
| Session expired | "Your session has expired. Please sign in again." | Informative |

**Security rule:** Never reveal whether an email address exists in the system.

---

## 10. Database Implementation Plan

No database changes required for authentication screens.

---

## 11. API Implementation Plan

No API changes required for authentication screens.

---

## 12. Non-negotiable constraints

1. All forms have client-side and server-side validation
2. Password fields never display values in plain text
3. Error messages never reveal whether an email exists
4. All forms accessible via keyboard
5. All error messages associated with fields via ARIA attributes

---

## 13. Immediate Next Steps

1. Implement login screen component
2. Implement registration screen component
3. Implement password reset flow
4. Implement OIDC/SSO integration
5. Implement account settings screens
6. Add form validation and error handling
7. Obtain design sign-off on authentication screens