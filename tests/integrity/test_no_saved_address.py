"""The shop keeps no address book: an email address never gives an address (F06)."""

from __future__ import annotations

import json
import sqlite3

from tests.integrity.helpers import second_platform, update_body
from tests.s2.conftest import Pair, create_body
from tests.s4.conftest import complete_body, handler_id, ready


def test_an_email_address_does_not_give_the_address_of_an_earlier_buyer(pair: Pair) -> None:
    ready(pair)  # buyer@example.com with an address in London
    other = second_platform(pair)
    c = other.create({"line_items": create_body()["line_items"]}).body
    line = c["line_items"][0]
    r = other.update(
        c["id"],
        {
            "line_items": [{"id": line["id"], "item": {"id": "demo_tshirt"}, "quantity": 1}],
            "buyer": {"email": "buyer@example.com"},
            "fulfillment": {"methods": [{"type": "shipping", "line_item_ids": [line["id"]]}]},
        },
    )
    assert r.status == 200, r.body
    assert not r.body["fulfillment"]["methods"][0].get("destinations")
    assert "1 Test Street" not in str(r.body)


def test_an_update_saves_no_customer_and_no_address(pair: Pair) -> None:
    def rows() -> list[int]:
        con = sqlite3.connect(pair.app.state.transactions_db)
        names = ("customers", "customer_addresses")
        out = [int(con.execute(f"SELECT COUNT(*) FROM {n}").fetchone()[0]) for n in names]
        con.close()
        return out

    before = rows()
    ready(pair)
    assert rows() == before


def test_a_destination_with_no_id_gets_one(pair: Pair) -> None:
    c = ready(pair)
    body = update_body(c)
    method = body["fulfillment"]["methods"][0]
    del method["destinations"][0]["id"], method["selected_destination_id"]
    r = pair.client.update(c["id"], body)
    assert r.status == 200 and r.body["fulfillment"]["methods"][0]["destinations"][0]["id"]


def test_the_privacy_text_says_what_the_shop_keeps(pair: Pair) -> None:
    text = pair.biz.get("/policies/privacy").text
    assert "keeps no personal data" not in text
    assert "name, email address and delivery address" in text


def test_the_order_webhook_has_the_address_of_the_checkout(pair: Pair) -> None:
    c = ready(pair)
    done = pair.client.complete(c["id"], complete_body(handler_id(c)))
    assert done.body["status"] == "completed"
    order = json.loads(pair.webhooks[0].content)
    destination = order["fulfillment"]["expectations"][0]["destination"]
    assert destination["street_address"] == "1 Test Street"
    assert destination["address_country"] == "GB"
