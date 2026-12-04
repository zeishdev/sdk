"""Unit tests for core paths the conformance scenarios exercise only indirectly."""

from __future__ import annotations

import asyncio
import io
import json
import tarfile
from pathlib import Path

import pytest
from fake_backend import FakeBackend
from zeish._exec import command_spec
from zeish._files import _UNPACK

import zeish


def _client(fake: FakeBackend) -> zeish.AsyncZeish:
    client = zeish.AsyncZeish("test-key", backend=fake)
    client.options = zeish.ClientOptions(
        api_key="test-key",
        ready_timeout=10,
        retry=zeish.RetryPolicy(initial_backoff=0.01, max_backoff=0.02),
    )
    return client


@pytest.fixture
async def fake():
    backend = FakeBackend()
    yield backend


async def test_dropped_run_stream_fails_without_unsupported_attach(fake: FakeBackend) -> None:
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        fake.drop_stream_after = 1000
        with pytest.raises(zeish.UnavailableError, match="Run stream dropped"):
            await sb.exec.run("i=0; while [ $i -lt 500 ]; do echo $i; i=$((i+1)); done")
        assert fake.faults.calls["exec.attach"] == 0


async def test_tar_upload_keeps_stdin_open_until_client_closes_it(tmp_path: Path) -> None:
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w") as tar:
        entry = tarfile.TarInfo("proof")
        entry.size = 2
        tar.addfile(entry, io.BytesIO(b"ok"))

    process = await asyncio.create_subprocess_exec(
        "sh", "-c", _UNPACK, "sh", str(tmp_path),
        stdin=asyncio.subprocess.PIPE,
    )
    assert process.stdin is not None
    try:
        process.stdin.write(archive.getvalue())
        await process.stdin.drain()
        async with asyncio.timeout(5):
            while not (tmp_path / "proof").exists():
                await asyncio.sleep(0.01)
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(process.wait(), timeout=0.2)
        process.stdin.close()
        assert await asyncio.wait_for(process.wait(), timeout=5) == 0
        assert (tmp_path / "proof").read_bytes() == b"ok"
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()


async def test_large_file_round_trips_through_exec(fake: FakeBackend, tmp_path) -> None:
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        src = tmp_path / "blob"
        src.write_bytes(b"x" * 300_000)
        await sb.files.upload(src, f"{fake.root}/blob")
        await sb.files.download(f"{fake.root}/blob", tmp_path / "back")
        assert (tmp_path / "back").read_bytes() == src.read_bytes()
        assert fake.faults.calls["exec.start"] >= 1


async def test_download_stages_outside_read_only_source_directory(
    fake: FakeBackend, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source_dir = fake.root / "read-only"
    source_dir.mkdir()
    source = source_dir / "payload"
    source.write_bytes(b"read me")
    source_dir.chmod(0o555)
    stages: list[Path] = []
    try:
        async with _client(fake) as z:
            sb = await z.sandboxes.create(template="t")
            exec_run = sb.files._exec_run

            async def record_stage(argv):
                result = await exec_run(argv)
                if argv[0] == "mktemp" and result.ok:
                    stage = Path(result.stdout.strip())
                    assert stage.parent == Path("/tmp")
                    assert await asyncio.to_thread(stage.is_dir)
                    stages.append(stage)
                return result

            monkeypatch.setattr(sb.files, "_exec_run", record_stage)
            target = tmp_path / "payload"
            await sb.files.download(str(source), target)
            assert target.read_bytes() == b"read me"
            with pytest.raises(FileNotFoundError):
                await sb.files.download(str(source_dir / "missing"), target)
            assert len(stages) == 2
            assert all(not stage.exists() for stage in stages)
    finally:
        source_dir.chmod(0o755)


async def test_exec_run_sends_stdin_through_send_input(fake: FakeBackend) -> None:
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        result = await sb.exec.run("cat", stdin=b"small input")
        assert result.stdout == "small input"
        assert result.execution_id in fake.executions
        assert fake.faults.calls["exec.send_input"] >= 2


async def test_truncated_download_fails_without_extracting_partial_data(
    fake: FakeBackend, tmp_path
) -> None:
    fake.run_cap = 64 * 1024
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        src = tmp_path / "blob"
        src.write_bytes(b"x" * 300_000)
        await sb.files.upload(src, f"{fake.root}/blob")
        target = tmp_path / "partial"
        with pytest.raises(zeish.UnavailableError, match="failed or was truncated"):
            await sb.files.download(f"{fake.root}/blob", target)
        assert not target.exists()


async def test_create_is_not_retried_without_idempotency(fake: FakeBackend) -> None:
    fake.faults.inject("create_sandbox", "unavailable")
    async with _client(fake) as z:
        with pytest.raises(zeish.UnavailableError):
            await z.sandboxes.create(template="t")
        assert fake.faults.calls["create_sandbox"] == 1


async def test_ephemeral_sandboxes_are_destroyed_on_close(fake: FakeBackend) -> None:
    z = _client(fake)
    eph = await z.sandboxes.create(template="t", ephemeral=True, ttl=600)
    keep = await z.sandboxes.create(template="t")
    assert eph.info.labels == {"zeish.dev/ephemeral": "true", "zeish.dev/ttl-seconds": "600"}
    await z.aclose()
    assert (
        fake.sandboxes[eph.id].status
        == zeish.sandbox.control.v1.control_pb2.SANDBOX_STATE_DESTROYED
    )
    assert (
        fake.sandboxes[keep.id].status
        != zeish.sandbox.control.v1.control_pb2.SANDBOX_STATE_DESTROYED
    )


async def test_create_many_is_all_or_nothing(fake: FakeBackend) -> None:
    async with _client(fake) as z:
        group = await z.sandboxes.create_many(4, template="t")
        assert len({sb.id for sb in group}) == 4
        fake.faults.inject("create_sandbox", "resource_exhausted")
        with pytest.raises(zeish.RateLimitedError):
            await z.sandboxes.create_many(3, template="t")
        live = [s for s in fake.sandboxes.values() if s.status == 3]
        assert len(live) == 4  # the two that succeeded in the failed group were destroyed


async def test_create_many_cancellation_drains_and_destroys_completed_members(
    fake: FakeBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    first_ready = asyncio.Event()
    second_started = asyncio.Event()
    second_drained = asyncio.Event()
    async with _client(fake) as z:
        create = z.sandboxes.create

        async def create_member(*, name, **kwargs):
            if name == "group-0":
                sb = await create(name=name, **kwargs)
                first_ready.set()
                return sb
            second_started.set()
            try:
                await asyncio.Event().wait()
            finally:
                second_drained.set()

        monkeypatch.setattr(z.sandboxes, "create", create_member)
        task = asyncio.create_task(z.sandboxes.create_many(2, name="group", template="t"))
        await asyncio.wait_for(asyncio.gather(first_ready.wait(), second_started.wait()), timeout=2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        assert second_drained.is_set()
        assert fake.faults.calls["delete_sandbox"] == 1
        assert await z.sandboxes.list() == []


async def test_internet_policy_is_sent_as_policy_json(fake: FakeBackend) -> None:
    async with _client(fake) as z:
        with pytest.raises(zeish.NotSupportedError, match="before its requested egress policy"):
            await z.sandboxes.create(
                template="t", internet=zeish.InternetPolicy.allow_only(["pypi.org"])
            )
        assert fake.faults.calls["create_sandbox"] == 0
        sb = await z.sandboxes.create(template="t")
        await sb.set_internet_policy(zeish.InternetPolicy.allow_only(["pypi.org"]))
        assert json.loads(fake.policy_rules[sb.id]) == {
            "mode": "allow-list",
            "destinations": ["pypi.org"],
        }
        await sb.set_internet_policy(None)
        assert fake.policy_rules[sb.id] == "null"


async def test_ready_wait_fails_fast_on_terminal_state(fake: FakeBackend) -> None:
    fake.ready_after = 10_000
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t", wait=False)
        fake.sandboxes[sb.id].status = zeish.sandbox.control.v1.control_pb2.SANDBOX_STATE_FAILED
        with pytest.raises(zeish.InvalidRequestError, match="failed"):
            await sb.wait_ready()


@pytest.mark.parametrize("target", ["refresh", "grant", "exec"])
async def test_ready_wait_bounds_awaited_operations(
    fake: FakeBackend, monkeypatch: pytest.MonkeyPatch, target: str
) -> None:
    entered = asyncio.Event()

    async def hang(*args, **kwargs):
        entered.set()
        await asyncio.Event().wait()

    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t", wait=False)
        if target != "refresh":
            await sb.refresh()
        if target == "refresh":
            monkeypatch.setattr(sb, "refresh", hang)
        elif target == "grant":
            monkeypatch.setattr(sb._access, "grant", hang)
        else:
            monkeypatch.setattr(sb.exec, "run", hang)

        with pytest.raises(zeish.ReadyTimeoutError):
            await asyncio.wait_for(sb.wait_ready(timeout=0.3), timeout=2)
        assert entered.is_set()


@pytest.mark.parametrize("probe", [zeish.ExecResult(1, "exited"), zeish.ExecResult(0, "timed_out")])
async def test_ready_wait_requires_successful_guest_probe(
    fake: FakeBackend, monkeypatch: pytest.MonkeyPatch, probe: zeish.ExecResult
) -> None:
    async def run(*args, **kwargs):
        return probe

    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t", wait=False)
        await sb.refresh()
        monkeypatch.setattr(sb.exec, "run", run)
        with pytest.raises(zeish.ReadyTimeoutError, match=f"probe {probe.state}"):
            await sb.wait_ready(timeout=0.05)


@pytest.mark.parametrize("cancel", [False, True], ids=["failure", "cancellation"])
async def test_clone_destroys_new_sandbox_when_readiness_is_interrupted(
    fake: FakeBackend, monkeypatch: pytest.MonkeyPatch, cancel: bool
) -> None:
    cloning = asyncio.Event()
    async with _client(fake) as z:
        parent = await z.sandboxes.create(template="t")

        async def wait_ready(clone):
            assert clone.id != parent.id
            cloning.set()
            if cancel:
                await asyncio.Event().wait()
            raise zeish.ReadyTimeoutError("clone probe failed")

        monkeypatch.setattr(type(parent), "wait_ready", wait_ready)
        if cancel:
            task = asyncio.create_task(parent.clone())
            await asyncio.wait_for(cloning.wait(), timeout=2)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            with pytest.raises(zeish.ReadyTimeoutError, match="clone probe failed"):
                await parent.clone()

        assert fake.faults.calls["delete_sandbox"] == 1
        assert (await z.sandboxes.get(parent.id)).info.status == "running"
        (clone_id,) = set(fake.sandboxes) - {parent.id}
        with pytest.raises(zeish.NotFoundError):
            await z.sandboxes.get(clone_id)


def test_command_spec_user_wrapping() -> None:
    assert command_spec("id", user="root").shell == "id"
    assert command_spec(["ls", "-la"], user="agent").shell == "su -s /bin/sh agent -c 'ls -la'"
    assert command_spec("id -u", user=1000).shell.startswith("setpriv --reuid=1000 --regid=1000")
    spec = command_spec(["echo", "hi"], cwd="/app", env={"A": "1"}, timeout=1.5)
    assert (
        list(spec.argv) == ["echo", "hi"] and spec.timeout_ms == 1500 and spec.working_dir == "/app"
    )


def test_sync_facade_drives_the_same_core(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeBackend()
    with zeish.Zeish("test-key", backend=fake) as z:
        with z.sandboxes.create(template="t") as sb:
            r = sb.exec.run("echo sync")
            assert r.stdout == "sync\n" and r.ok
            events = list(sb.exec.stream("printf a; printf b >&2"))
            assert isinstance(events[0], zeish.Started) and isinstance(events[-1], zeish.Exited)
            sb_id = sb.id
        assert (
            fake.sandboxes[sb_id].status
            == zeish.sandbox.control.v1.control_pb2.SANDBOX_STATE_DESTROYED
        )


def test_missing_credentials_is_a_clear_error(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.delenv("ZEISH_API_KEY", raising=False)
    monkeypatch.delenv("ZEISH_ACCESS_TOKEN", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    with pytest.raises(ValueError, match="ZEISH_API_KEY"):
        zeish.ClientOptions.resolve()


@pytest.mark.parametrize("source", ["environment", "config"])
def test_explicit_bearer_overrides_ambient_api_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, source: str
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("ZEISH_API_KEY", raising=False)
    monkeypatch.setenv("ZEISH_ACCESS_TOKEN", "ambient-bearer")
    if source == "environment":
        monkeypatch.setenv("ZEISH_API_KEY", "ambient-api-key")
    else:
        config = tmp_path / ".config" / "zeish.env"
        config.parent.mkdir()
        config.write_text("ZEISH_API_KEY=ambient-api-key\n")

    assert zeish.ClientOptions.resolve(bearer_token="explicit").auth_headers() == {
        "authorization": "Bearer explicit",
        "x-zeish-client": "python",
    }
    assert zeish.ClientOptions.resolve(api_key="explicit").auth_headers()["x-api-key"] == "explicit"
    with pytest.raises(ValueError, match="either api_key= or bearer_token="):
        zeish.ClientOptions.resolve(api_key="explicit", bearer_token="explicit")
