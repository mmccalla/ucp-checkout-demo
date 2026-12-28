# ADR 0019: Only the platform that made a checkout can use it

- Status: accepted by Mark McCalla on 27 Dec 2026 (correction plan, change 8).
- Finding: F05.

## Context

Each platform with a valid signature could read, change, complete or cancel each checkout, if it knew the checkout id. A checkout has the name and the address of the buyer. `Get Order` had an owner check. The checkout operations had none.

## Decision

1. The gate saves the platform profile URL of each new checkout in the table `ucp_demo_checkout_owner`. It does this before it sends the Create response.
2. If the save fails, the response is HTTP 503. The platform sends the same `Idempotency-Key` again and gets the stored checkout.
3. Get, Update, Complete and Cancel of a different platform get `not_found`. This is the same body as for an id that does not exist. Thus the answer does not tell that the checkout exists.
4. The gate reads the profile URL with the pattern of the profile resolver. The old gate pattern also accepted `x-profile="..."`. A platform could then name a different owner than the profile whose keys were checked.
5. The owner of an order is the owner of its checkout. Thus a platform can use Get Order when it gets the first webhook, before the Complete response (F13).

## Consequences

- A checkout that was made before this change has no owner. The platform must make a new checkout.
- With signature enforcement off (gate G5 only), the profile URL is a claim and not a proof.
