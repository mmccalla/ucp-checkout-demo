"""Fixtures for the checkout integrity tests (artefact analysis of 27 Dec 2026, F01 to F14)."""

from __future__ import annotations

import pathlib
from collections.abc import Iterator

import pytest

from tests.s2.conftest import Pair, make_pair


@pytest.fixture
def pair(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Pair]:
    yield from make_pair(tmp_path, monkeypatch)
