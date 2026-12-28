"""The approval gate: the spend limits of DM-06 (FR-09). Our own choice, not a UCP rule.

- (a) GBP 50.00 for each payment, GBP 100.00 each day, GBP only, one shop, TEST only.
- The gate is code. The agent part cannot change it (02-design.md section 2, item 3).
- The ledger reserves the amount before Complete. It gives the amount back only if the shop
  answers that there is no order. An unknown result keeps the amount (ADR 0022).
"""

from __future__ import annotations

import contextlib
import datetime as dt
import os
import pathlib
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from ucp_core.constants import ROOT

from .money import display

PER_PAYMENT = 5000
PER_DAY = 10000
CURRENCY = "GBP"
TEXT = {
    "per_payment": "This payment is more than the demo limit. You did not pay. "
    "The per-payment limit is £50.00.",
    "daily": "This payment is more than the demo limit. You did not pay. "
    "The daily limit is £100.00. Spent today: {spent}.",
    "currency": "Demo stopped. The currency is {currency}. The demo pays in GBP only.",
    "allowlist": "Demo stopped. This shop is not on the allowlist of the agent.",
    "not_test": "Demo stopped. The shop is not in TEST mode.",
}


@dataclass
class Reason:
    code: str
    text: str


def _ledger_file() -> pathlib.Path:
    return pathlib.Path(
        os.environ.get("PLATFORM_SPEND_FILE", str(ROOT / ".run" / "platform-spend.sqlite"))
    )


class Ledger:
    """The amounts of today, one row for each checkout (F11, ADR 0022).

    `reserve` compares with the daily limit and saves the amount in one write transaction. Thus
    payments at the same time cannot pass the limit together.
    """

    def __init__(self, path: pathlib.Path | None = None) -> None:
        self.path = path or _ledger_file()

    @contextlib.contextmanager
    def _write(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
        try:
            con.execute("BEGIN IMMEDIATE")
            con.execute(
                "CREATE TABLE IF NOT EXISTS spend (checkout_id TEXT PRIMARY KEY, "
                "date TEXT NOT NULL, amount INTEGER NOT NULL, currency TEXT NOT NULL)"
            )
            yield con
            con.execute("COMMIT")
        finally:
            con.close()  # without COMMIT, the change is rolled back

    def spent_today(self, today: dt.date | None = None, exclude: str = "") -> int:
        """The sum of today, without the checkout `exclude`."""
        with self._write() as con:
            return _sum(con, today, exclude)

    def reserve(
        self, checkout_id: str, amount: int, currency: str, today: dt.date | None = None
    ) -> bool:
        """Save the amount if it is in the daily limit. Return False if it is not."""
        with self._write() as con:
            if _sum(con, today, checkout_id) + amount > PER_DAY:
                return False
            con.execute(
                "INSERT OR REPLACE INTO spend VALUES (?, ?, ?, ?)",
                (checkout_id, _day(today), amount, currency),
            )
            return True

    def release(self, checkout_id: str) -> None:
        """Give the amount back. Call this only if the shop made no charge."""
        with self._write() as con:
            con.execute("DELETE FROM spend WHERE checkout_id = ?", (checkout_id,))


def _day(today: dt.date | None) -> str:
    return (today or dt.date.today()).isoformat()


def _sum(con: sqlite3.Connection, today: dt.date | None, exclude: str) -> int:
    row = con.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM spend "
        "WHERE date = ? AND currency = ? AND checkout_id != ?",
        (_day(today), CURRENCY, exclude),
    ).fetchone()
    return int(row[0])


def gate(
    *,
    total: int,
    currency: str,
    environment: Any,
    business_profile_url: str,
    allowlist: list[str],
    spent_today: int,
) -> list[Reason]:
    reasons: list[Reason] = []
    if environment != "TEST":
        reasons.append(Reason("not_test", TEXT["not_test"]))
    if business_profile_url not in allowlist:
        reasons.append(Reason("allowlist", TEXT["allowlist"]))
    if currency != CURRENCY:
        reasons.append(Reason("currency", TEXT["currency"].format(currency=currency)))
        return reasons
    if total > PER_PAYMENT:
        reasons.append(Reason("per_payment", TEXT["per_payment"]))
    elif spent_today + total > PER_DAY:
        spent = display(spent_today, CURRENCY)
        reasons.append(Reason("daily", TEXT["daily"].format(spent=spent)))
    return reasons
