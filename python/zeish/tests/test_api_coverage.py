"""Fails when a protobuf method has no SDK caller and no stated reason to be left out.

Modelled on ``cmd/zeishctl/src/coverage.rs``. Callers name the control method as a
string (``"stop_sandbox"``) or call the generated stub (``.run(``).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
PROTO = ROOT / "packages" / "sandbox-sdk" / "proto"
SRC = Path(__file__).resolve().parents[1] / "src" / "zeish"

# Whole services the SDK deliberately does not call.
SKIPPED_SERVICES = {
    "AdminService": "Superadmin only.",
    "McpGuestControlService": "Served by the guest for the platform's own MCP supervisor.",
    "McpControlService": "Declared in the schema, but neither apps/api nor sandboxd serves it.",
    "AppService": "Serves the zeishctl installer and the dashboard banner; not an agent workflow.",
    "SandboxSessionService": "Hand fencing for external harnesses; apps/api does not serve it.",
}

# Single methods the SDK deliberately does not call.
SKIPPED_METHODS = {
    "TemplateService.AdminUpdateTemplate": "Platform operator action.",
    "BillingService.ClosePeriod": "Platform operator action.",
    "AuthService.Logout": "Ends a dashboard cookie session; the SDK authenticates with API keys.",
    "FilesService.ListDirectory": "Duplicate of the sandbox data plane behind `sandbox.files`.",
    "FilesService.ReadFile": "Duplicate of the sandbox data plane behind `sandbox.files`.",
    "FilesService.WriteFile": "Duplicate of the sandbox data plane behind `sandbox.files`.",
    "SandboxDataService.ReadFile": "Unary form; `sandbox.files.read` uses ReadFileStream.",
    "SandboxDataService.WriteFile": "Unary form; `sandbox.files.write` uses WriteFileStream.",
    "SupportService.AdminListTickets": "Superadmin only.",
    "SupportService.AdminGetTicket": "Superadmin only.",
    "SupportService.AdminReplyTicket": "Superadmin only.",
    "SupportService.AdminSetTicketStatus": "Superadmin only.",
    "SupportService.AdminGetOperations": "Superadmin only.",
    "SupportService.AdminQueryLogs": "Superadmin only.",
}

# Methods the SDK does not wrap yet. Shrink-only: wrapping one makes the test fail
# until it is deleted from here, so the list cannot go stale.
NOT_YET_WRAPPED = {
    "SandboxControlService": {"GetLiveMetrics", "ListLiveMetrics"},
}  # fmt: skip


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
    # Handwritten modules only; generated stubs are not callers.
    return "".join(p.read_text() for p in SRC.glob("*.py") if p.name != "_proto_ref.py")


def called(src: str, method: str) -> bool:
    return f'"{snake(method)}"' in src or f".{snake(method)}(" in src


def pending(service: str, method: str) -> bool:
    listed = NOT_YET_WRAPPED.get(service, set())
    return "*" in listed or method in listed


@pytest.mark.skipif(not PROTO.is_dir(), reason="only the repository checkout has the schema")
def test_every_user_facing_rpc_has_a_caller() -> None:
    src = source()
    methods = rpcs()
    assert len(methods) > 100, f"only {len(methods)} methods found"
    missing, stale = [], []
    for service, method in methods:
        if service in SKIPPED_SERVICES or f"{service}.{method}" in SKIPPED_METHODS:
            continue
        has = called(src, method)
        if pending(service, method):
            if has:
                stale.append(f"{service}.{method}")
        elif not has:
            missing.append(f"{service}.{method}")
    assert not missing, f"no Python SDK caller for: {missing}"
    assert not stale, f"now wrapped; remove from NOT_YET_WRAPPED: {stale}"
