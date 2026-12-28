"""Fixtures for the checkout integrity tests (artefact analysis of 27 Dec 2026, F01 to F14)."""

from __future__ import annotations

import pathlib
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from platform_app import main as pmain

from tests.s2.conftest import Pair, make_pair


@pytest.fixture
def pair(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Pair]:
    yield from make_pair(tmp_path, monkeypatch)


@pytest.fixture
def web(
    pair: Pair, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv("PLATFORM_SPEND_FILE", str(tmp_path / "spend.sqlite"))
    monkeypatch.setenv("PLATFORM_AUDIT_DB", str(tmp_path / "audit.sqlite"))
    monkeypatch.setenv("PLATFORM_WEBHOOK_DB", str(tmp_path / "webhooks.db"))
    pmain.set_client(pair.client, pair.timeline)
    yield TestClient(pmain.app)
    pmain.set_client(None)
