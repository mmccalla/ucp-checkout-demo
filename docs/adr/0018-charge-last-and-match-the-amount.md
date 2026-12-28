# ADR 0018: Charge last and match the approved amount

- Status: accepted by Mark McCalla on 27 Dec 2026 (decisions D1, D3 and D4 of the correction plan).
- Findings: F01, F02, F03, F04.

## Context

The sample charged the buyer before it examined the product and it accepted Complete for a checkout with open errors. The mock provider gave back an old approval for a new total. Thus an approval for GBP 23 could make an order for GBP 43.

## Decision

1. Complete makes an order only from `ready_for_complete`. Else the response is HTTP 200 with the checkout and its error messages. There is no charge.
2. The sequence is: product check, stock reservation, charge, order. A payment failure rolls the stock reservation back.
3. The mock provider refuses a used key that has a different amount or currency (HTTP 409).
4. The Business also compares the amount and the currency of each approval with the total. A difference gives HTTP 409 `payment_amount_mismatch` and no order. This is a demo code. It is not in the UCP specification.
5. The small corrections stay in `tools/vendor/patch_sample.py` (P18 to P20). The demo does not move to a newer sample.

## Known limits

- There is no void and no automatic recovery. If the Business stops after an approval and before the database commit, the provider keeps an approval with no order. If the total does not change, the next Complete uses that approval again. If the total changes, Complete gives `payment_amount_mismatch` until the total is the same as before. A real payment service needs a void.
- The database write lock is held while the Business calls the provider (timeout 5 s). This is acceptable for one demo process. It is not acceptable for a live shop.
