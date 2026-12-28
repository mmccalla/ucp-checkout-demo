# ADR 0020: The approval covers all that the review page shows

- Status: accepted by Mark McCalla on 27 Dec 2026 (correction plan, change 10).
- Finding: F07 and part of F17.

## Context

The review page showed the items and the totals. It did not show the buyer, the address, the delivery option or the warnings of the shop. The approval hash did not include them. Thus an address could change after the approval and the payment continued.

## Decision

1. The review page shows the buyer, each address, each delivery option with its price and the messages of the shop.
2. The approval hash also includes `buyer`, `fulfillment`, `messages` and `links`.
3. The Platform gets the checkout again before Complete. If the hash is different, the Platform discards the token and shows a new review. The buyer must approve again.

## Consequences

- A shop that changes the text of a message between two Get calls causes a second approval. This is the safe result.
