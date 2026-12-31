# P02-012 — Authentication & Account Screens

**Product:** InvoiceTruth  
**Phase:** 02 — Design & User Experience  
**Prompt:** P02-012  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Authentication Screens Overview

P02-012 defines the authentication and account management screens for InvoiceTruth, including login, registration, password reset, OIDC, and account settings.

---

## 2. Login Screen

| Element | Description | State |
|---------|-------------|-------|
| Logo | InvoiceTruth brand mark | Default |
| Email input | Email address field | Default, Focus, Error |
| Password input | Password field with show/hide | Default, Focus, Error |
| Remember me | Checkbox for session persistence | Default, Checked |
| Forgot password | Link to password reset | Default |
| Sign in button | Primary action button | Default, Loading, Disabled |
| OIDC option | "Sign in with SSO" button | Default |
| Register link | "Create account" link | Default |
| Error message | Displayed below form | Error state |

---

## 3. Registration Screen

| Element | Description | State |
|---------|-------------|-------|
| Logo | InvoiceTruth brand mark | Default |
| Full name input | User's full name | Default, Focus, Error |
| Email input | Email address field | Default, Focus, Error |
| Password input | Password field with strength indicator | Default, Focus, Error |
| Confirm password | Password confirmation field | Default, Focus, Error |
| Organization name | New organization name | Default, Focus, Error |
| Create account button | Primary action | Default, Loading, Disabled |
| Login link | "Already have an account?" link | Default |
| Error message | Displayed below form | Error state |

---

## 4. Password Reset Screen

| Element | Description | State |
|---------|-------------|-------|
| Email input | Email for reset link | Default, Focus, Error |
| Send reset button | Primary action | Default, Loading, Disabled |
| Back to login link | Return to login | Default |
| Success message | "Check your email" | Success state |
| Error message | Displayed below form | Error state |

---

## 5. Password Reset Confirmation Screen

| Element | Description | State |
|---------|-------------|-------|
| New password input | New password field | Default, Focus, Error |
| Confirm new password | Confirmation field | Default, Focus, Error |
| Reset button | Primary action | Default, Loading, Disabled |
| Success message | "Password reset complete" | Success state |
| Error message | Displayed below form | Error state |

---

## 6. OIDC / SSO Authentication

| Element | Description | State |
|---------|-------------|-------|
| Provider buttons | Google, Microsoft, Okta, etc. | Default, Loading |
| Email input | For provider selection | Default, Focus, Error |
| Redirect | To provider auth page | Automatic |
| Callback | Return from provider | Automatic |
| Account linking | Link existing account | Default |

---

## 7. Account Settings Screens

### 7.1 Profile Settings

| Element | Description | State |
|---------|-------------|-------|
| Profile picture | Upload or remove image | Default, Uploading |
| Full name | Editable text field | Default, Focus, Error |
| Email | Editable email field | Default, Focus, Error |
| Phone | Optional phone field | Default, Focus, Error |
| Timezone | Dropdown selector | Default |
| Language | Dropdown selector | Default |
| Save changes | Primary action button | Default, Loading, Disabled |

### 7.2 Security Settings

| Element | Description | State |
|---------|-------------|-------|
| Current password | Password verification field | Default, Focus, Error |
| New password | Password change field | Default, Focus, Error |
| Confirm new password | Confirmation field | Default, Focus, Error |
| Change password | Primary action button | Default, Loading, Disabled |
| Two-factor auth | Toggle for 2FA | Default, On, Off |
| Recovery codes | Display or regenerate | Default |

### 7.3 Notification Settings

| Element | Description | State |
|---------|-------------|-------|
| Email notifications | Toggle per category | Default, On, Off |
| Push notifications | Toggle per category | Default, On, Off |
| SMS notifications | Toggle per category | Default, On, Off |
| Marketing emails | Toggle | Default, On, Off |
| Save preferences | Primary action button | Default, Loading, Disabled |

---

## 8. Form Validation Rules

| Field | Validation | Error Message |
|-------|------------|---------------|
| Email | Valid email format | "Please enter a valid email address" |
| Password | Minimum 12 characters, complexity | "Password must be at least 12 characters" |
| Confirm password | Match password field | "Passwords do not match" |
| Organization name | Required, max 100 chars | "Organization name is required" |
| Full name | Required, max 100 chars | "Full name is required" |

---

## 9. Database Implementation Plan

No database changes required for authentication screens.

---

## 10. API Implementation Plan

No API changes required for authentication screens.

---

## 11. Non-negotiable constraints

1. All forms must have client-side and server-side validation
2. Password fields never display values in plain text
3. Error messages never reveal whether an email exists
4. All forms accessible via keyboard
5. All error messages associated with fields via ARIA

---

## 12. Immediate Next Steps

1. Implement login screen component
2. Implement registration screen component
3. Implement password reset flow
4. Implement OIDC/SSO integration
5. Implement account settings screens
6. Add form validation and error handling
7. Obtain design sign-off on authentication screens