"""Only the platform that made a checkout can read or change it (F05)."""

from __future__ import annotations

import sqlite3

import pytest
from business_app import store

from tests.integrity.helpers import OTHER_PROFILE, second_platform, update_body
from tests.s2.conftest import PROFILE_URL, Pair, create_body
from tests.s4.conftest import complete_body, handler_id, ready


def test_a_second_platform_gets_not_found_for_each_operation(pair: Pair) -> None:
    c, other = ready(pair), second_platform(pair)
    unknown = other.get("no-such-checkout").body
    answers = [
        other.get(c["id"]),
        other.update(c["id"], update_body(c, quantity=2)),
        other.complete(c["id"], complete_body(handler_id(c))),
        other.cancel(c["id"]),
    ]
    # The answer is the same as for an id that does not exist.
    assert [r.body for r in answers] == [unknown] * 4
    assert unknown["messages"][0]["code"] == "not_found"
    assert pair.psp.attempts == []
    mine = pair.client.get(c["id"]).body
    assert mine["status"] == "ready_for_complete" and mine["line_items"][0]["quantity"] == 1


def test_a_second_profile_name_in_the_header_does_not_change_the_owner(
    pair: Pair, monkeypatch: pytest.MonkeyPatch
) -> None:
    c, other = ready(pair), second_platform(pair)
    assert other.get(c["id"]).body["messages"][0]["code"] == "not_found"
    # The signature is checked with the keys of `profile=`. `x-profile=` is another parameter.
    agent = {"UCP-Agent": f'x-profile="{PROFILE_URL}"; profile="{OTHER_PROFILE}"'}
    plain = other._headers
    monkeypatch.setattr(other, "_headers", lambda *a: plain(*a) | agent)
    assert other.get(c["id"]).body["messages"][0]["code"] == "not_found"


def test_a_store_error_is_not_reported_as_an_unknown_checkout(
    pair: Pair, monkeypatch: pytest.MonkeyPatch
) -> None:
    c = ready(pair)

    def locked(db: str, checkout_id: str) -> str | None:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(store, "checkout_owner", locked)
    r = pair.client.get(c["id"])
    assert r.status == 503 and r.body["code"] == "store_unavailable"


def test_create_gives_no_checkout_when_the_owner_is_not_saved(
    pair: Pair, monkeypatch: pytest.MonkeyPatch
) -> None:
    save = store.set_checkout_owner
    calls: list[str] = []

    def fail_once(db: str, checkout_id: str, profile_url: str) -> None:
        calls.append(checkout_id)
        if len(calls) == 1:
            raise sqlite3.OperationalError("database is locked")
        save(db, checkout_id, profile_url)

    monkeypatch.setattr(store, "set_checkout_owner", fail_once)
    r = pair.client.create(create_body())  # the client sends the same key again after HTTP 503
    assert r.tries == 2 and calls[0] == calls[1] == r.body["id"]
    assert pair.client.get(r.body["id"]).body["id"] == r.body["id"]
