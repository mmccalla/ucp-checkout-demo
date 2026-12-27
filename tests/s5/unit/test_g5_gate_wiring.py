"""G5 is a gate of the current slice, and its test server sends no simulated events (change 3)."""

from __future__ import annotations

import pathlib
import tomllib

import gate


def test_g5_is_in_the_current_slice() -> None:
    cfg = tomllib.loads((gate.ROOT / "tools/gates/gates.toml").read_text())
    assert "G5" in cfg["slices"][cfg["current_slice"]]
    assert (gate.ROOT / "tools/gates/g5.py").exists()


def test_the_suite_business_does_not_simulate_order_events(tmp_path: pathlib.Path) -> None:
    # The suite starts one webhook receiver for each test, on the same port. A simulated shipped or
    # delivered event of one test reached the receiver of the next test. There it used the HTTP 500
    # that `test_transient_failure_retries_preserve_event_identity` prepares for its own event.
    env = gate.business_env(tmp_path, "secret")
    assert env["BUSINESS_SIMULATE_ORDER_EVENTS"] == "false"
