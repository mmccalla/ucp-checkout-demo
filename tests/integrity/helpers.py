"""Request helpers for the checkout integrity tests."""

from __future__ import annotations

import sqlite3
from typing import Any

from tests.s2.conftest import Pair


def update_body(
    checkout: dict[str, Any],
    *,
    option: str | None = "gb-standard",
    quantity: int = 1,
    **address: str,
) -> dict[str, Any]:
    """A full Update body. `address` replaces fields of the first destination."""
    line, method = checkout["line_items"][0], checkout["fulfillment"]["methods"][0]
    destination = {**method["destinations"][0], **address}
    group = {"id": method["groups"][0]["id"], "selected_option_id": option}
    return {
        "line_items": [
            {"id": line["id"], "item": {"id": line["item"]["id"]}, "quantity": quantity}
        ],
        "buyer": checkout.get("buyer")
        or {"email": "buyer@example.com", "first_name": "Test", "last_name": "Buyer"},
        "fulfillment": {
            "methods": [
                {
                    "id": method["id"],
                    "type": "shipping",
                    "line_item_ids": method["line_item_ids"],
                    "destinations": [destination],
                    "selected_destination_id": destination["id"],
                    "groups": [group],
                }
            ]
        },
    }


def total(checkout: dict[str, Any]) -> int:
    return next(int(t["amount"]) for t in checkout["totals"] if t["type"] == "total")


def set_stock(pair: Pair, quantity: int, product: str = "demo_tshirt") -> None:
    con = sqlite3.connect(pair.app.state.transactions_db, timeout=5)
    con.execute("UPDATE inventory SET quantity = ? WHERE product_id = ?", (quantity, product))
    con.commit()
    con.close()


def stock(pair: Pair, product: str = "demo_tshirt") -> int:
    con = sqlite3.connect(pair.app.state.transactions_db, timeout=5)
    row = con.execute("SELECT quantity FROM inventory WHERE product_id = ?", (product,)).fetchone()
    con.close()
    return int(row[0])
