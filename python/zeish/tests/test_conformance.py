"""Python runner for the language-agnostic conformance suite (sdks/conformance).

Maps each scenario step onto the zeish core API. Target ``fake`` (default) uses the
in-process fake backend; ``region`` uses ZEISH_API_KEY / ZEISH_API_URL /
ZEISH_CONFORMANCE_TEMPLATE against a real dev region.
"""

from __future__ import annotations

import os
import random
import re
import tempfile
import uuid
from pathlib import Path
from typing import Any

import pytest
import yaml
from fake_backend import FakeBackend

import zeish

SCENARIOS = Path(__file__).resolve().parents[2].parent / "conformance" / "scenarios"
TARGET = os.environ.get("ZEISH_CONFORMANCE_TARGET", "fake")
ERRORS = {
    "not_found": zeish.NotFoundError,
    "file_not_found": zeish.PathNotFoundError,
    "not_supported": zeish.NotSupportedError,
    "unavailable": zeish.UnavailableError,
    "invalid_argument": zeish.InvalidRequestError,
    "auth": zeish.AuthError,
}


def _scenarios() -> list[Any]:
    out = []
    for path in sorted(SCENARIOS.glob("*.yaml")):
        spec = yaml.safe_load(path.read_text())
        marks = []
        if spec.get("target", TARGET) != TARGET:
            marks.append(
                pytest.mark.skip(reason=f"{spec['id']} runs on target {spec['target']} only")
            )
        out.append(pytest.param(spec, id=spec["id"], marks=marks))
    return out


class Runner:
    def __init__(
        self, client: zeish.AsyncZeish, fake: FakeBackend | None, template: str, tmp: Path
    ) -> None:
        self.client = client
        self.fake = fake
        self.vars = {"TEMPLATE": template}
        self.tmp = tmp
        self.sandboxes: dict[str, zeish.AsyncSandbox] = {}
        self.jobs: dict[str, zeish.AsyncExecution] = {}

    def sub(self, value: Any) -> Any:
        if isinstance(value, str):
            return re.sub(r"\$\{(\w+)\}", lambda m: self.vars[m.group(1)], value)
        if isinstance(value, dict):
            return {k: self.sub(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.sub(v) for v in value]
        return value

    def sb(self, args: dict[str, Any]) -> zeish.AsyncSandbox:
        return self.sandboxes[args.get("sandbox", "main")]

    async def setup(self, needs: list[str]) -> None:
        if "sandbox" in needs:
            sb = await self.client.sandboxes.create(template=self.vars["TEMPLATE"], ephemeral=True)
            self.sandboxes["main"] = sb
            if self.fake:
                self.vars["ROOT"] = str(self.fake.root)
            else:
                self.vars["ROOT"] = f"/tmp/zeish-conformance-{uuid.uuid4().hex[:8]}"
                await sb.exec.run(["mkdir", "-p", self.vars["ROOT"]])

    async def step(self, op: str, args: dict[str, Any]) -> Any:
        args = self.sub(args or {})
        if op.startswith("fault."):
            if self.fake is None:
                return None
            if op == "fault.inject":
                self.fake.faults.inject(args["rpc"], args["code"], args.get("times", 1))
            elif op == "fault.expire_tokens":
                self.fake.expire_tokens()
            elif op == "fault.drop_stream_after_bytes":
                self.fake.drop_stream_after = (
                    int(args) if not isinstance(args, dict) else args["bytes"]
                )
            return None
        handler = getattr(self, "op_" + op.replace(".", "_"))
        return await handler(args)

    # -- sandbox ---------------------------------------------------------------------------
    async def op_sandbox_create(self, a: dict[str, Any]) -> Any:
        if "snapshot" in a:
            return await self.client.sandboxes.create(source=zeish.SnapshotSource(a["snapshot"]))
        return await self.client.sandboxes.create(template=a["template"], ephemeral=True)

    async def op_sandbox_refresh(self, a: dict[str, Any]) -> Any:
        return await self.sb(a).refresh()

    async def op_sandbox_snapshot(self, a: dict[str, Any]) -> Any:
        return await self.sb(a).snapshot(a.get("name"))

    async def op_sandbox_clone(self, a: dict[str, Any]) -> Any:
        child = await self.sb(a).clone()
        self.sandboxes[a["as"]] = child
        return child

    async def op_sandbox_destroy(self, a: dict[str, Any]) -> Any:
        return await self.sb(a).destroy()

    async def op_templates_from_image(self, a: dict[str, Any]) -> Any:
        return await self.client.templates.from_image(a["image"])

    # -- exec ------------------------------------------------------------------------------
    def _exec_kwargs(self, a: dict[str, Any]) -> tuple[Any, dict[str, Any]]:
        cmd = a["argv"] if "argv" in a else a["cmd"]
        kw: dict[str, Any] = {}
        if "stdin" in a:
            kw["stdin"] = a["stdin"].encode()
        if "env" in a:
            kw["env"] = a["env"]
        if "cwd" in a:
            kw["cwd"] = a["cwd"]
        if "timeout_ms" in a:
            kw["timeout"] = a["timeout_ms"] / 1000
        return cmd, kw

    async def op_exec_run(self, a: dict[str, Any]) -> Any:
        cmd, kw = self._exec_kwargs(a)
        return await self.sb(a).exec.run(cmd, **kw)

    async def op_exec_stream(self, a: dict[str, Any]) -> Any:
        cmd, kw = self._exec_kwargs(a)
        return [ev async for ev in self.sb(a).exec.stream(cmd, **kw)]

    async def op_exec_start(self, a: dict[str, Any]) -> Any:
        self.jobs[a["as"]] = await self.sb(a).exec.start(a["cmd"])

    async def op_exec_send_input(self, a: dict[str, Any]) -> Any:
        return await self.jobs[a["job"]].send_input(a["data"].encode(), close=a.get("close", False))

    async def op_exec_wait(self, a: dict[str, Any]) -> Any:
        return await self.jobs[a["job"]].wait(timeout=60)

    async def op_exec_attach(self, a: dict[str, Any]) -> Any:
        return [ev async for ev in self.jobs[a["job"]].attach()]

    async def op_exec_signal(self, a: dict[str, Any]) -> Any:
        return await self.jobs[a["job"]].signal(a.get("signal", "term"))

    # -- files -----------------------------------------------------------------------------
    async def op_files_upload(self, a: dict[str, Any]) -> Any:
        local = self.tmp / f"up-{uuid.uuid4().hex[:6]}"
        if "local_tree" in a:
            for rel, content in a["local_tree"].items():
                (local / rel).parent.mkdir(parents=True, exist_ok=True)
                (local / rel).write_text(content)
        else:
            spec = a["local_file"]
            local.write_bytes(_file_bytes(spec))
            if "mode" in spec:
                local.chmod(int(str(spec["mode"]), 8))
        return await self.sb(a).files.upload(local, a["remote"])

    async def op_files_download(self, a: dict[str, Any]) -> Any:
        local = self.tmp / f"down-{uuid.uuid4().hex[:6]}"
        await self.sb(a).files.download(a["remote"], local)
        return local

    async def op_files_write(self, a: dict[str, Any]) -> Any:
        return await self.sb(a).files.write(a["path"], a["content"].encode())

    async def op_files_read(self, a: dict[str, Any]) -> Any:
        return await self.sb(a).files.read(a["path"])

    async def op_files_exists(self, a: dict[str, Any]) -> Any:
        return await self.sb(a).files.exists(a["path"])

    async def op_files_remove(self, a: dict[str, Any]) -> Any:
        return await self.sb(a).files.remove(a["path"], recursive=a.get("recursive", False))


def _file_bytes(spec: dict[str, Any]) -> bytes:
    if "random_bytes" in spec:
        return random.Random(spec["seed"]).randbytes(spec["random_bytes"])
    return spec["content"].encode()


def _events_summary(events: list[Any]) -> dict[str, Any]:
    out = b"".join(e.data for e in events if isinstance(e, zeish.Output) and e.stream == "stdout")
    err = b"".join(e.data for e in events if isinstance(e, zeish.Output) and e.stream == "stderr")
    exits = [e for e in events if isinstance(e, zeish.Exited)]
    assert len(exits) == 1, f"expected exactly one Exited, got {len(exits)}"
    kinds = {zeish.Started: "started", zeish.Output: "output", zeish.Exited: "exited"}
    return {
        "stdout": out,
        "stderr": err,
        "exit_code": exits[0].exit_code,
        "state": exits[0].state,
        "first": kinds[type(events[0])],
        "last": kinds[type(events[-1])],
    }


def check(result: Any, expect: dict[str, Any]) -> None:
    if (
        isinstance(result, list)
        and result
        and isinstance(result[0], (zeish.Started, zeish.Output, zeish.Exited))
    ):
        view: dict[str, Any] = _events_summary(result)
    elif isinstance(result, zeish.ExecResult):
        view = {
            "stdout": result.stdout_bytes,
            "stderr": result.stderr_bytes,
            "exit_code": result.exit_code,
            "state": result.state,
            "not_ok": not result.ok,
        }
    else:
        view = {}
    for key, want in expect.items():
        if key in ("stdout", "stderr"):
            assert view[key].decode() == want, f"{key}: {view[key]!r} != {want!r}"
        elif key == "stdout_contains":
            assert want in view["stdout"].decode()
        elif key == "stdout_lines":
            assert len(view["stdout"].decode().splitlines()) == want
        elif key == "stdout_last_line":
            assert view["stdout"].decode().splitlines()[-1] == want
        elif key in ("state", "exit_code", "first", "last", "not_ok"):
            assert view[key] == want, f"{key}: {view[key]!r} != {want!r}"
        elif key == "status":
            assert result.status == want
        elif key == "content":
            data = result.read_bytes() if isinstance(result, Path) else result
            assert data == want.encode()
        elif key == "tree":
            got = {
                str(p.relative_to(result)): p.read_text() for p in result.rglob("*") if p.is_file()
            }
            assert got == want
        elif key == "value":
            assert result == want
        elif key in ("random_bytes", "seed"):
            assert result.read_bytes() == _file_bytes(expect)
        else:
            raise AssertionError(f"unknown assertion {key!r}")


@pytest.mark.parametrize("scenario", _scenarios())
async def test_conformance(scenario: dict[str, Any]) -> None:
    fake: FakeBackend | None = None
    if TARGET == "fake":
        fake = FakeBackend()
        client = zeish.AsyncZeish("test-key", backend=fake, ready_timeout=10)
        client.options = zeish.ClientOptions(
            api_key="test-key",
            ready_timeout=10,
            retry=zeish.RetryPolicy(initial_backoff=0.01, max_backoff=0.05),
        )
        template = "tmpl-fake"
    else:
        client = zeish.AsyncZeish()
        template = os.environ["ZEISH_CONFORMANCE_TEMPLATE"]
    with tempfile.TemporaryDirectory() as tmp:
        runner = Runner(client, fake, template, Path(tmp))
        try:
            await runner.setup(scenario.get("needs", []))
            for i, step in enumerate(scenario["steps"]):
                expect = step.get("expect") or {}
                ((op, args),) = ((k, v) for k, v in step.items() if k != "expect")
                where = f"{scenario['id']} step {i + 1} ({op})"
                if "error" in expect:
                    with pytest.raises(ERRORS[expect["error"]]):
                        await runner.step(op, args)
                    continue
                result = await runner.step(op, args)
                try:
                    check(result, expect)
                except AssertionError as err:
                    raise AssertionError(f"{where}: {err}") from err
        finally:
            await client.aclose()
