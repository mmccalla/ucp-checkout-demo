"""An Idempotency-Key belongs to one platform and one operation type (F09).

signatures.md "Idempotency Key Requirements" (UCP 9c9d6fc): the key is unique "Per-client,
per-operation type". The payload match uses the SHA-256 of the raw body bytes.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

import httpx2
import pytest
import ucp_sigs
from business_app import store
from ucp_core import jwk

from tests.integrity.helpers import OTHER_PROFILE
from tests.s2.conftest import BUSINESS, PROFILE_URL, Pair, create_body
from tests.s4.conftest import ready

KEY = "7d0f1c1e-3a55-4c0e-9d5e-1f2b3c4d5e6f"


def send(
    pair: Pair, method: str, path: str, raw: bytes, profile: str = PROFILE_URL
) -> httpx2.Response:
    """A signed request with exact body bytes and a fixed key."""
    headers = {
        "UCP-Agent": f'profile="{profile}"',
        "Request-Id": "rid",
        "Idempotency-Key": KEY,
        "Content-Type": "application/json",
    }
    kid = jwk.public_jwk(pair.key)["kid"]
    headers |= ucp_sigs.sign_request(pair.key, kid, method, BUSINESS + path, headers, raw)
    return pair.biz.request(method, path, content=raw, headers=headers)


def _create(pair: Pair, profile: str = PROFILE_URL, indent: int | None = None) -> httpx2.Response:
    raw = json.dumps(create_body(), indent=indent).encode()
    return send(pair, "POST", "/checkout-sessions", raw, profile)


def test_the_same_request_gets_the_same_checkout(pair: Pair) -> None:
    assert _create(pair).json()["id"] == _create(pair).json()["id"]
    assert store.checkout_count(pair.app.state.transactions_db) == 1


def test_a_second_platform_can_use_the_same_key(pair: Pair) -> None:
    mine, theirs = _create(pair).json(), _create(pair, OTHER_PROFILE).json()
    assert mine["id"] != theirs["id"]


def test_the_same_values_in_different_bytes_are_a_conflict(pair: Pair) -> None:
    assert _create(pair).status_code < 300
    r = _create(pair, indent=2)
    assert r.status_code == 409 and r.json()["code"] == "idempotency_conflict"


def test_a_different_operation_type_can_use_the_same_key(pair: Pair) -> None:
    c = _create(pair).json()
    r = send(pair, "POST", f"/checkout-sessions/{c['id']}/cancel", b"")
    assert r.status_code == 200 and r.json()["status"] == "canceled"


def test_the_same_key_for_a_different_checkout_is_a_conflict(pair: Pair) -> None:
    ids = [ready(pair)["id"], ready(pair)["id"]]
    codes = [send(pair, "POST", f"/checkout-sessions/{i}/cancel", b"").status_code for i in ids]
    assert codes == [200, 409]


def test_a_store_error_stops_the_request(pair: Pair, monkeypatch: pytest.MonkeyPatch) -> None:
    def locked(*args: Any) -> bool:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(store, "claim_key", locked)
    r = _create(pair)
    assert r.status_code == 503 and "retry-after" in r.headers
    assert store.checkout_count(pair.app.state.transactions_db) == 0


def test_old_claims_are_removed_with_the_old_records(pair: Pair) -> None:
    db = pair.app.state.transactions_db
    assert store.claim_key(db, "old", "/p", "d") is True
    con = sqlite3.connect(db)
    con.execute("UPDATE ucp_demo_idempotency_claim SET created_at = '2020-01-01T00:00:00+00:00'")
    con.commit()
    con.close()
    store.purge_old_keys(db)
    assert store.claim_key(db, "old", "/p", "other") is True
