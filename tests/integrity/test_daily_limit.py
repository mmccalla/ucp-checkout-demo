"""Payments at the same time cannot spend more than the daily limit (F11)."""

from __future__ import annotations

import datetime as dt
import pathlib
from concurrent.futures import ThreadPoolExecutor

import pytest
from platform_app.pay import policy
from platform_app.pay.policy import Ledger


@pytest.fixture
def path(tmp_path: pathlib.Path) -> pathlib.Path:
    return tmp_path / "spend.sqlite"


def test_six_payments_at_the_same_time_spend_100_pounds_at_most(path: pathlib.Path) -> None:
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda i: Ledger(path).reserve(f"c{i}", 2300, "GBP"), range(6)))
    assert results.count(True) == 4
    assert Ledger(path).spent_today() == 9200 <= policy.PER_DAY


def test_a_checkout_has_one_reservation(path: pathlib.Path) -> None:
    led = Ledger(path)
    assert led.reserve("c1", 5000, "GBP") and led.reserve("c2", 5000, "GBP")
    assert led.reserve("c2", 4000, "GBP") is True  # a new try for c2 replaces its amount
    assert led.spent_today() == 9000 and led.spent_today(exclude="c2") == 5000
    led.release("c1")
    assert led.spent_today() == 4000


def test_the_limit_starts_again_on_the_next_day(path: pathlib.Path) -> None:
    led, day = Ledger(path), dt.date(2026, 12, 27)
    assert led.reserve("c1", 10000, "GBP", day) is True
    assert led.reserve("c2", 1, "GBP", day) is False
    assert led.reserve("c2", 1, "GBP", day + dt.timedelta(days=1)) is True
