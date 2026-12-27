"""Complete makes an order only for a checkout that is ready (F01, F03, F04)."""

from __future__ import annotations

import importlib
import sqlite3
from typing import Any

import httpx2
import pytest
from business_app import psp_client

from tests.integrity.helpers import set_stock, stock, total, update_body
from tests.s2.conftest import Pair, create_body
from tests.s4.conftest import complete_body, handler_id, ready


def _codes(body: dict[str, Any]) -> list[str]:
    return [m["code"] for m in body.get("messages", [])]


def test_an_undeliverable_address_gives_no_charge_and_no_order(pair: Pair) -> None:
    c = ready(pair)
    u = pair.client.update(c["id"], update_body(c, address_country="FR"))
    assert u.body["status"] == "incomplete"
    r = pair.client.complete(c["id"], complete_body(handler_id(c)))
    assert (r.status, r.body["status"]) == (200, "incomplete")
    assert _codes(r.body) == ["address_undeliverable"]
    assert "order" not in r.body and pair.psp.attempts == []


def test_a_stock_error_stops_complete_until_an_update_clears_it(pair: Pair) -> None:
    c = ready(pair)
    u = pair.client.update(c["id"], update_body(c, quantity=5000))
    assert _codes(u.body) == ["out_of_stock"]
    set_stock(pair, 9000)  # the stock returns, but the checkout still shows the error
    r = pair.client.complete(c["id"], complete_body(handler_id(c)))
    assert (r.status, r.body["status"]) == (200, "incomplete")
    assert "order" not in r.body and pair.psp.attempts == []
    assert pair.client.update(c["id"], update_body(c)).body["status"] == "ready_for_complete"
    done = pair.client.complete(c["id"], complete_body(handler_id(c)))
    assert done.body["status"] == "completed"


def test_a_checkout_with_no_delivery_option_gets_a_missing_message(pair: Pair) -> None:
    c = pair.client.create(create_body()).body
    r = pair.client.complete(c["id"], complete_body(handler_id(c)))
    assert (r.status, r.body["status"]) == (200, "incomplete")
    assert r.body["messages"][0]["code"] == "missing_fulfillment_info"
    assert r.body["messages"][0]["severity"] == "recoverable"
    assert pair.psp.attempts == []


def test_an_option_that_is_not_offered_is_refused(pair: Pair) -> None:
    c = ready(pair)
    r = pair.client.update(c["id"], update_body(c, option="does-not-exist"))
    assert r.status == 400 and _codes(r.body) == ["invalid_request"]
    after = pair.client.get(c["id"]).body
    assert after["status"] == "ready_for_complete" and total(after) == 2300


def test_a_removed_product_gives_no_charge(pair: Pair) -> None:
    c = ready(pair)
    con = sqlite3.connect(pair.tmp / "data" / "products.db")
    con.execute("DELETE FROM products WHERE id = 'demo_tshirt'")
    con.commit()
    con.close()
    r = pair.client.complete(c["id"], complete_body(handler_id(c)))
    assert r.status == 400 and pair.psp.attempts == []


def test_a_declined_payment_gives_the_stock_back(pair: Pair) -> None:
    c = ready(pair)
    before = stock(pair)
    pair.psp.outcome = "decline"
    r = pair.client.complete(c["id"], complete_body(handler_id(c)))
    assert "order" not in r.body and _codes(r.body) == ["payment_failed"]
    assert stock(pair) == before
    assert pair.client.get(c["id"]).body["status"] == "ready_for_complete"


def test_an_unreachable_provider_gives_the_stock_back(
    pair: Pair, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused", request=request)

    c = ready(pair)
    before = stock(pair)
    down = psp_client.make_authorizer("http://psp.test", httpx2.MockTransport(refuse))
    monkeypatch.setattr(importlib.import_module("config"), "PAYMENT_AUTHORIZER", down)
    r = pair.client.complete(c["id"], complete_body(handler_id(c)))
    assert r.status == 503 and stock(pair) == before
    assert pair.client.get(c["id"]).body["status"] == "ready_for_complete"
