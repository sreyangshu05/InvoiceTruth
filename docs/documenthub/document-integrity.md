# Document Integrity and Duplicate Handling

**Status:** PARTIAL

The upload service calculates SHA-256 and byte count server-side and compares optional client claims. Checksum lookup is scoped to an organization. Idempotency keys safely return a previous upload only when checksums match; key reuse with different bytes conflicts.

No duplicate review API, UI, reviewer decision, or duplicate-related audit event exists. Identical content must not be automatically merged or deleted; implement a tenant-scoped, non-destructive review flow only after a product policy is approved.
