"""Fails when a protobuf method has no SDK caller and no stated reason to be left out.

The reasons are in ``sdks/spec/spec.json``, shared with the other clients. Callers name the
control method as a string (``"stop_sandbox"``) or call the generated stub (``.run(``).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
PROTO = ROOT / "packages" / "sandbox-sdk" / "proto"
SRC = Path(__file__).resolve().parents[1] / "src" / "zeish"

SPEC = json.loads((ROOT / "sdks" / "spec" / "spec.json").read_text()) if PROTO.is_dir() else {}
GENERATED = {"_proto_ref.py", "_spec.py"}


def snake(method: str) -> str:
    return re.sub(r"(?<!^)([A-Z])", r"_\1", method).lower()


def rpcs() -> list[tuple[str, str]]:
    out = []
    for path in sorted(PROTO.rglob("*.proto")):
        service = ""
        for line in path.read_text().splitlines():
            line = line.strip()
            if m := re.match(r"service (\w+)", line):
                service = m.group(1)
            if m := re.match(r"rpc (\w+)", line):
                out.append((service, m.group(1)))
    return out


def source() -> str:
    # Handwritten modules only; generated stubs and lists are not callers.
    return "".join(p.read_text() for p in SRC.glob("*.py") if p.name not in GENERATED)


def called(src: str, method: str) -> bool:
    return f'"{snake(method)}"' in src or f".{snake(method)}(" in src


@pytest.mark.skipif(not PROTO.is_dir(), reason="only the repository checkout has the schema")
def test_every_user_facing_rpc_has_a_caller() -> None:
    src = source()
    methods = rpcs()
    assert len(methods) > 100, f"only {len(methods)} methods found"
    missing, stale = [], []
    for service, method in methods:
        if service in SPEC["not_called"] or f"{service}.{method}" in SPEC["not_called"]:
            continue
        has = called(src, method)
        if f"{service}.{method}" in SPEC["not_yet_wrapped"]:
            if has:
                stale.append(f"{service}.{method}")
        elif not has:
            missing.append(f"{service}.{method}")
    assert not missing, f"no Python SDK caller for: {missing}"
    assert not stale, f"now wrapped; remove from not_yet_wrapped in spec.json: {stale}"
