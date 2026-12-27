"""An approval pays only for the amount and the currency that it approved (F02)."""

from __future__ import annotations

import types
from typing import Any

import httpx2
import pytest
from business_app import psp_client
from exceptions import UcpError
from psp_mock.main import Store

from tests.integrity.helpers import stock, total, update_body
from tests.s2.conftest import Pair
from tests.s4.conftest import complete_body, handler_id, ready

CHARGE = {
    "idempotency_key": "c1",
    "token": "examplePaymentMethodToken",
    "handler_id": "gpay",
    "amount": 2300,
    "currency": "GBP",
}


def test_an_approval_for_23_pounds_cannot_make_an_order_for_43(pair: Pair) -> None:
    c = ready(pair)
    pair.psp.charge(CHARGE | {"idempotency_key": c["id"]})  # approved, then no order was made
    u = pair.client.update(c["id"], update_body(c, quantity=2)).body
    assert u["status"] == "ready_for_complete" and total(u) == 4300
    before = stock(pair)
    r = pair.client.complete(c["id"], complete_body(handler_id(c)))
    assert r.status == 409 and r.body["code"] == "payment_amount_mismatch"
    assert "order" not in r.body and stock(pair) == before
    assert len(pair.psp.approved) == 1


@pytest.mark.parametrize("change", [{"amount": 4300}, {"currency": "EUR"}])
def test_the_mock_provider_refuses_a_used_key_with_other_values(change: dict[str, Any]) -> None:
    st = Store()
    assert st.charge(CHARGE)[1]["status"] == "approved"
    status, out = st.charge(CHARGE | change)
    assert (status, out["code"]) == (409, "idempotency_conflict")
    assert st.charge(CHARGE)[1]["replayed"] is True


@pytest.mark.parametrize("answer", [{"amount": 1}, {"currency": "EUR"}, {"amount": None}])
def test_the_business_compares_the_approval_with_the_total(answer: dict[str, Any]) -> None:
    approval = {"status": "approved", "id": "x", "amount": 2300, "currency": "GBP"} | answer
    pay = psp_client.make_authorizer(
        "http://psp.test", httpx2.MockTransport(lambda r: httpx2.Response(200, json=approval))
    )
    line = types.SimpleNamespace(type="total", amount=2300)
    checkout = types.SimpleNamespace(id="c1", currency="GBP", totals=[line])
    with pytest.raises(UcpError) as e:
        pay("gpay", {"token": "t"}, checkout)
    assert e.value.code == "payment_amount_mismatch"
