"""Run every example against the in-process fake, so they can't drift from the API."""

from __future__ import annotations

import runpy
from pathlib import Path

import pytest
from fake_backend import FakeBackend

import zeish

EXAMPLES = sorted((Path(__file__).parents[2] / "examples").glob("*.py"))


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
async def test_example(path: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    backend = FakeBackend()
    real = zeish.AsyncZeish
    monkeypatch.setattr(zeish, "AsyncZeish", lambda: real("test-key", backend=backend))
    monkeypatch.setenv("ZEISH_TEMPLATE", "tmpl-fake")
    monkeypatch.setenv("REMOTE_DIR", str(tmp_path / "remote"))

    await runpy.run_path(str(path))["main"]()


def test_examples_were_found() -> None:
    assert EXAMPLES
