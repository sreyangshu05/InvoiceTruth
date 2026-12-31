# Document Preview Security

**Status:** NOT IMPLEMENTED; security requirements only

No preview endpoint or renderer exists. Do not render original business files inline. Before implementation, approve supported preview types, isolate parsing/rendering from the API, enforce tenant authorization on every request, use short-lived backend-mediated access, prevent active content execution, set restrictive content/security headers, and test stale/guessed identifiers. Current downloads require `security_scan_status=clean`; no scanner can currently set that state.
