"""F13: the platform can read its order as soon as it has the Complete response."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

import httpx2
import pytest
from business_app import store
from business_app.gate import ORDER, Gate

from tests.integrity.helpers import second_platform
from tests.s2.conftest import Pair
from tests.s4.conftest import complete_body, handler_id, ready


def test_the_owner_is_saved_before_the_response_is_sent(
    pair: Pair, monkeypatch: pytest.MonkeyPatch
) -> None:
    log: list[str] = []
    real = store.set_order_owner

    def record(*a: Any) -> None:
        log.append("owner")
        real(*a)

    monkeypatch.setattr(store, "set_order_owner", record)
    gate = pair.app.state.gate
    real_sign = gate.sign_key  # the gate signs the response just before it sends it
    assert real_sign is not None
    import ucp_sigs

    sign = ucp_sigs.sign_response

    def signed(*a: Any, **k: Any) -> Any:
        log.append("response")
        return sign(*a, **k)

    monkeypatch.setattr(ucp_sigs, "sign_response", signed)
    c = ready(pair)
    done = pair.client.complete(c["id"], complete_body(handler_id(c)))
    assert done.body["status"] == "completed"
    assert log == ["owner", "response"]
    order = pair.client.get_order(done.body["order"]["id"])
    assert order.body["id"] == done.body["order"]["id"]


def test_a_failed_owner_write_does_not_hide_the_completed_order(
    pair: Pair, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The buyer has paid at this point. The platform must get the result.
    def fail(*_a: Any) -> None:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(store, "set_order_owner", fail)
    c = ready(pair)
    done = pair.client.complete(c["id"], complete_body(handler_id(c)))
    assert done.status == 200 and done.body["status"] == "completed"
    # The owner of the order is the owner of its checkout, so Get Order still works.
    assert pair.client.get_order(done.body["order"]["id"]).body["id"] == done.body["order"]["id"]


def test_the_order_can_be_read_when_its_first_webhook_arrives(pair: Pair) -> None:
    # The webhook leaves before the Complete response.
    answers: list[Any] = []

    def on_webhook(request: httpx2.Request) -> httpx2.Response:
        order_id = json.loads(request.content)["id"]
        if not answers:
            match = ORDER.match(f"/orders/{order_id}")
            assert match is not None
            answers.append(gate._order_access(match, headers, "GET"))
        return httpx2.Response(200)

    gate = Gate(pair.app, pair.app.state.gate)
    headers = {"ucp-agent": f'profile="{pair.client.profile_url}"'}
    pair.webhook_target["fn"] = on_webhook
    c = ready(pair)
    pair.client.complete(c["id"], complete_body(handler_id(c)))
    assert answers == [None]  # None: the gate permits the request


def test_a_second_platform_cannot_read_the_order(pair: Pair) -> None:
    c = ready(pair)
    done = pair.client.complete(c["id"], complete_body(handler_id(c)))
    r = second_platform(pair).get_order(done.body["order"]["id"])
    assert r.body["messages"][0]["code"] == "unauthorized"
