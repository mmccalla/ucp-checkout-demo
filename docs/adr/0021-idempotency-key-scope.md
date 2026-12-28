# ADR 0021: Scope of the Idempotency-Key

- Status: accepted by Mark McCalla on 27 Dec 2026 (correction plan, change 11).
- Finding: F09.

## Context

The specification says that a key is unique "Per-client, per-operation type" and that the payload match uses the SHA-256 of the raw body bytes (signatures.md, UCP `9c9d6fc`). The sample used one key space for all platforms. Thus a second platform with the same key and the same body got the checkout of the first platform. The sample also compared the values and not the bytes.

## Decision

1. The gate makes a scoped key from the platform profile URL, the operation type and the `Idempotency-Key`. The sample stores its result with the scoped key. The sample code does not change.
2. The gate binds the scoped key to the path and to the SHA-256 of the raw body, in one database statement, before the route runs. A different request with the same key gets HTTP 409.
3. If the store does not answer, the response is HTTP 503 and nothing runs.

## Consequences

- A key stays bound after a request that failed. A platform must use a new key when it changes the body. The specification has the same rule.
- Results that were stored before this change are not found again.
