"""The review shows and the approval covers all that the buyer agrees to (F07)."""

from __future__ import annotations

import copy
import pathlib
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from platform_app import main as pmain
from platform_app.checkout_client import Result
from platform_app.pay import approval

from tests.s2.conftest import Pair
from tests.s4.conftest import ready

Edit = Callable[[dict[str, Any]], None]
WARNING = {"type": "warning", "code": "age_check", "content": "The courier asks for your age."}


@pytest.fixture
def web(
    pair: Pair, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv("PLATFORM_SPEND_FILE", str(tmp_path / "spend.jsonl"))
    monkeypatch.setenv("PLATFORM_AUDIT_DB", str(tmp_path / "audit.sqlite"))
    monkeypatch.setenv("PLATFORM_WEBHOOK_DB", str(tmp_path / "webhooks.db"))
    pmain.set_client(pair.client, pair.timeline)
    yield TestClient(pmain.app)
    pmain.set_client(None)


def shop_answers(pair: Pair, monkeypatch: pytest.MonkeyPatch, edit: Edit) -> None:
    """The next Get Checkout answers have the change of `edit`."""
    real = pair.client.get

    def get(checkout_id: str) -> Result:
        res = real(checkout_id)
        res.body = copy.deepcopy(res.body)
        edit(res.body)
        return res

    monkeypatch.setattr(pair.client, "get", get)


def test_the_review_has_the_buyer_the_address_and_the_delivery_option(
    pair: Pair, web: TestClient
) -> None:
    rv = web.get(f"/api/checkout/{ready(pair)['id']}/review").json()["review"]
    assert rv["ok"] is True
    assert rv["buyer"] == {"name": "Test Buyer", "email": "buyer@example.com"}
    (delivery,) = rv["deliveries"]
    assert delivery["address"] == ["1 Test Street", "London", "SW1A 1AA", "GB"]
    assert delivery["option"] == "Standard delivery (UK)" and delivery["price"] == "£3.00"
    assert rv["messages"] == []


def test_the_review_has_the_warnings_of_the_shop(
    pair: Pair, web: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = ready(pair)
    shop_answers(pair, monkeypatch, lambda b: b.update(messages=[WARNING]))
    rv = web.get(f"/api/checkout/{c['id']}/review").json()["review"]
    assert [m["content"] for m in rv["messages"]] == [WARNING["content"]]


def _address(b: dict[str, Any]) -> None:
    b["fulfillment"]["methods"][0]["destinations"][0]["street_address"] = "9 Other Road"


def _buyer(b: dict[str, Any]) -> None:
    b["buyer"]["email"] = "other@example.com"


def _terms(b: dict[str, Any]) -> None:
    b["links"][0]["url"] = "https://localhost:9443/policies/new-terms"


def _warning(b: dict[str, Any]) -> None:
    b["messages"] = [WARNING]


@pytest.mark.parametrize("edit", [_address, _buyer, _terms, _warning])
def test_a_change_after_the_approval_stops_the_payment(
    pair: Pair, web: TestClient, monkeypatch: pytest.MonkeyPatch, edit: Edit
) -> None:
    c = ready(pair)
    url = f"/api/checkout/{c['id']}"
    before = web.get(url + "/review").json()["review"]["approval_hash"]
    shop_answers(pair, monkeypatch, edit)
    r = web.post(url + "/pay", json={"approval_hash": before, "payment_data": {}}).json()
    assert r["outcome"] == "changed"
    assert r["review"]["ok"] is True and r["review"]["approval_hash"] != before
    assert pair.psp.attempts == []


def test_the_hash_does_not_change_when_nothing_changes(pair: Pair) -> None:
    c = ready(pair)
    again = pair.client.get(c["id"]).body
    args = ("https://localhost:9443/.well-known/ucp", "gpay")
    assert approval.approval_hash(c, *args) == approval.approval_hash(again, *args)
