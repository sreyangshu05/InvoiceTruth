# DocumentHub Bulk Operations

**Status:** NOT IMPLEMENTED

There is no bulk API or selection/action UI. A future batch API must reauthorize each document within the active tenant, bound batch size, avoid leaking IDs across tenants, return independent per-item outcomes, be idempotent where possible, and audit each consequential result. No batch operation should bypass the single-document lifecycle rules.
