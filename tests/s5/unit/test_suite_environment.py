"""G5 runs the suite in its own locked environment (plan change 1, finding F16)."""

from __future__ import annotations

import pathlib
import subprocess
import tomllib

import gate
import pytest


def _locked(lock: pathlib.Path) -> set[str]:
    return {p["name"] for p in tomllib.loads(lock.read_text())["package"]}


def test_the_suite_lock_has_httpx_and_the_demo_lock_does_not() -> None:
    # The suite at the pin imports `httpx`. The demo uses `httpx2` only (ADR 0017).
    assert {"httpx", "pytest", "ucp-sdk", "absl-py"} <= _locked(gate.HERE / "uv.lock")
    assert "httpx" not in _locked(gate.ROOT / "uv.lock")


def test_ensure_suite_env_syncs_the_lock_and_returns_its_python(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[list[str], str]] = []

    def run(cmd: list[str], **kw: object) -> subprocess.CompletedProcess[str]:
        env = kw["env"]
        assert isinstance(env, dict)
        calls.append((cmd, env["UV_PROJECT_ENVIRONMENT"]))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(gate.subprocess, "run", run)
    python = gate.ensure_suite_env(tmp_path / "venv")
    assert python == tmp_path / "venv" / "bin" / "python"
    assert calls == [
        (["uv", "sync", "--locked", "--project", str(gate.HERE)], str(tmp_path / "venv"))
    ]
