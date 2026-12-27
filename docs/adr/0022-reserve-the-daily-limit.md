# ADR 0022: Reserve the daily limit before the payment

- Status: accepted by Mark McCalla on 27 Dec 2026 (correction plan, change 12).
- Finding: F11. This changes the ledger of ADR 0009.

## Context

The Platform read the amount of the day, paid and then added the payment to a file. Payments at the same time all read the old amount. Six payments of GBP 23 could spend GBP 138 with a limit of GBP 100.

## Decision

1. The ledger is an SQLite file with one row for each checkout (`.run/platform-spend.sqlite` or `PLATFORM_SPEND_FILE`).
2. Before Complete, the Platform compares with the limit and saves the amount in one write transaction (`BEGIN IMMEDIATE`).
3. The Platform gives the amount back only if the shop answers with the status `ready_for_complete` or `incomplete`. These answers say that there is no order.
4. After an unknown result or an error, the amount stays reserved until the end of the day. Thus the limit can stop a payment too early, but it cannot let a payment pass the limit.

## Consequences

- The amounts in the old file `.run/platform-spend.jsonl` are not used. On the day of the change, the count starts at zero.
