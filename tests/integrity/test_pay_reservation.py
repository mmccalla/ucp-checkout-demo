"""The payment route reserves the amount before it sends Complete (F11)."""

from __future__ import annotations

from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from platform_app.pay.policy import Ledger

from tests.s2.conftest import Pair
from tests.s4.conftest import TOKEN, ready

PAYMENT_DATA = {
    "apiVersion": 2,
    "apiVersionMinor": 0,
    "paymentMethodData": {
        "type": "CARD",
        "description": "Visa 1234",
        "info": {"cardNetwork": "VISA", "cardDetails": "1234"},
        "tokenizationData": {"type": "PAYMENT_GATEWAY", "token": TOKEN},
    },
}


def approve(web: TestClient, checkout_id: str) -> str:
    review = web.get(f"/api/checkout/{checkout_id}/review").json()["review"]
    assert review["ok"] is True
    return str(review["approval_hash"])


def pay(web: TestClient, checkout_id: str, approval: str) -> dict[str, Any]:
    body = {"approval_hash": approval, "payment_data": PAYMENT_DATA}
    out: dict[str, Any] = web.post(f"/api/checkout/{checkout_id}/pay", json=body).json()
    return out


def test_a_payment_that_would_pass_the_limit_is_not_sent(
    pair: Pair, web: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = ready(pair)
    approval = approve(web, c["id"])
    # Another payment takes the rest of the limit after the last check of this one.
    real = Ledger.reserve

    def late(self: Ledger, checkout_id: str, amount: int, currency: str) -> bool:
        assert real(self, "other", 9000, "GBP")
        return real(self, checkout_id, amount, currency)

    monkeypatch.setattr(Ledger, "reserve", late)
    out = pay(web, c["id"], approval)
    assert out["outcome"] == "limit"
    assert [g["code"] for g in out["review"]["gate"]] == ["daily"]
    assert pair.psp.attempts == [] and Ledger().spent_today() == 9000


def test_a_completed_payment_counts_one_time(pair: Pair, web: TestClient) -> None:
    c = ready(pair)
    out = pay(web, c["id"], approve(web, c["id"]))
    assert out["m9"] == {"result": "approved"}
    assert Ledger().spent_today() == 2300


def test_a_declined_payment_gives_the_amount_back(pair: Pair, web: TestClient) -> None:
    c = ready(pair)
    pair.psp.outcome = "decline"
    out = pay(web, c["id"], approve(web, c["id"]))
    assert out["m9"]["result"] == "declined" and Ledger().spent_today() == 0


def test_an_unknown_result_keeps_the_amount(
    pair: Pair, web: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = ready(pair)
    approval = approve(web, c["id"])
    real = pair.client.http.request

    def lost(method: str, url: str, **kw: Any) -> httpx2.Response:
        if url.endswith("/complete"):
            real(method, url, **kw)
            pair.client.http = _Down()  # type: ignore[assignment]
            raise httpx2.ReadError("response lost")
        return real(method, url, **kw)

    monkeypatch.setattr(pair.client.http, "request", lost)
    pay(web, c["id"], approval)
    assert len(pair.psp.approved) == 1 and Ledger().spent_today() == 2300


class _Down:
    def request(self, *args: Any, **kw: Any) -> httpx2.Response:
        raise httpx2.ConnectError("down")
