"""The SDK's public surface and retries match ``sdks/spec/spec.json``, as every client's must."""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from typing import Any

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError
from fake_backend import FakeBackend

import zeish
from zeish import _errors, _spec, _transport

SPEC = json.loads((Path(__file__).resolve().parents[3] / "spec" / "spec.json").read_text())

# How Python spells what the spec names. ``from`` is a keyword.
RENAMED = {"start": "from", "end": "to"}
# Opening and closing a session need the owner token. TypeScript sets it for the other
# desktop calls with ``desktop.withOwner``.
OWNER_TOKEN_CALLS = {"open_session", "close_session"}


def surface() -> dict[str, Any]:
    client = zeish.AsyncZeish("test-key", backend=FakeBackend())
    classes = {
        "client": zeish.AsyncZeish,
        "sandbox": zeish.AsyncSandbox,
        "exec": zeish.AsyncExec,
        "exec_result": zeish.ExecResult,
        "execution": zeish.AsyncExecution,
        "terminal": zeish.AsyncTerminal,
        "files": zeish.AsyncFiles,
        "artifacts": zeish.AsyncArtifacts,
        "desktop": zeish.AsyncDesktop,
    }
    for name, value in vars(client).items():
        if type(value).__name__.startswith("Async"):
            classes[name] = type(value)
    out: dict[str, Any] = {}
    for prefix, cls in classes.items():
        for name in dir(cls):
            if name.startswith("_"):
                continue
            if isinstance(inspect.getattr_static(cls, name), property):
                out[f"{prefix}.{name}"] = "property"
            elif callable(getattr(cls, name)):
                out[f"{prefix}.{name}"] = arguments(cls, getattr(cls, name))
    out["client.close"] = out.pop("client.aclose")
    return out


def arguments(cls: type, method: Any) -> list[str]:
    names: set[str] = set()
    for name, parameter in inspect.signature(method).parameters.items():
        if name == "self":
            continue
        if name == "owner_token" and cls is zeish.AsyncDesktop:
            if method.__name__ not in OWNER_TOKEN_CALLS:
                continue
        if parameter.kind is not inspect.Parameter.VAR_KEYWORD:
            names.add(RENAMED.get(name, name))
        elif cls is zeish.AsyncLimits:
            names.update(zeish.LIMITS)
        else:  # create_many passes the rest on to create.
            names.update(arguments(cls, zeish.AsyncSandboxes.create))
    return sorted(names)


def test_public_surface() -> None:
    assert surface() == SPEC["operations"]


def test_every_error_kind_has_a_class() -> None:
    for code in Code:
        kind = SPEC["errors"].get(code.value)
        error = _errors.translate(ConnectError(code, "x"))
        assert type(error) is (_errors._BY_KIND[kind] if kind else zeish.ZeishError)
        assert error.code == code.value


@pytest.mark.parametrize("code", list(Code))
async def test_only_listed_calls_and_codes_are_retried(code: Code) -> None:
    options = zeish.ClientOptions(retry=zeish.RetryPolicy(initial_backoff=0, max_backoff=0))

    async def tries(context: str, **kwargs: Any) -> int:
        count = 0

        async def fail() -> None:
            nonlocal count
            count += 1
            raise ConnectError(code, "x")

        with pytest.raises(zeish.ZeishError):
            await _transport.call(fail, options, context=context, **kwargs)
        return count

    listed = _spec.RETRY_ATTEMPTS if code.value in SPEC["retry"]["codes"] else 1
    assert await tries("get_sandbox") == listed
    assert await tries("create_sandbox") == listed
    assert await tries("exec.start") == 1
    assert await tries("get_sandbox", retry=False) == 1


async def test_a_keyed_call_repeats_its_key() -> None:
    client = zeish.AsyncZeish("test-key", backend=FakeBackend())
    client.options = zeish.ClientOptions(
        api_key="test-key", retry=zeish.RetryPolicy(initial_backoff=0, max_backoff=0)
    )
    keys: list[str | None] = []

    class Resources:
        async def create_volume(self, _request: Any, *, headers: Any, timeout_ms: int) -> None:
            keys.append(headers.get("Idempotency-Key"))
            raise ConnectError(Code.UNAVAILABLE, "x")

        async def delete_volume(self, _request: Any, *, headers: Any, timeout_ms: int) -> None:
            keys.append(headers.get("Idempotency-Key"))
            raise ConnectError(Code.UNAVAILABLE, "x")

    client._backend.resources = Resources()
    for _ in range(2):
        with pytest.raises(zeish.UnavailableError):
            await client.volumes.create("data", "eu", 10)
    first, second = keys[: _spec.RETRY_ATTEMPTS], keys[_spec.RETRY_ATTEMPTS :]
    assert first[0] and set(first) == {first[0]}
    assert second[0] and set(second) == {second[0]}
    assert first[0] != second[0]

    keys.clear()
    with pytest.raises(zeish.UnavailableError):
        await client.volumes.delete("v1")
    assert keys == [None]


def test_a_missing_path_is_both_a_zeish_and_a_python_error() -> None:
    error = zeish.PathNotFoundError("/x does not exist in the sandbox")
    assert isinstance(error, zeish.NotFoundError)
    assert isinstance(error, FileNotFoundError)
    assert (str(error), error.code) == ("/x does not exist in the sandbox", "not_found")
