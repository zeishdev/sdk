"""Unit tests for core paths the conformance scenarios exercise only indirectly."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import os
import unicodedata
from pathlib import Path

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError
from fake_backend import FakeBackend, FakeData, FakeExec
from zeish._exec import command_spec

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


async def test_large_file_round_trips_through_exec(fake: FakeBackend, tmp_path) -> None:
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        src = tmp_path / "blob"
        src.write_bytes(b"x" * 300_000)
        await sb.files.upload(src, f"{fake.root}/blob")
        await sb.files.download(f"{fake.root}/blob", tmp_path / "back")
        assert (tmp_path / "back").read_bytes() == src.read_bytes()


async def test_every_stream_is_closed_when_a_call_returns(
    fake: FakeBackend, tmp_path, monkeypatch
) -> None:
    open_streams: list[str] = []

    def tracked(cls: type, method: str) -> None:
        original = getattr(cls, method)

        async def stream(self, *args, **kwargs):
            open_streams.append(method)
            try:
                async for msg in original(self, *args, **kwargs):
                    yield msg
                    await asyncio.sleep(0)
            finally:
                open_streams.remove(method)

        monkeypatch.setattr(cls, method, stream)

    for cls, method in [
        (FakeExec, "run"),
        (FakeExec, "attach"),
        (FakeExec, "open_terminal"),
        (FakeData, "read_file_stream"),
    ]:
        tracked(cls, method)

    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        files = sb.files
        await files.write("a", b"x" * 300_000)
        for call in (
            lambda: files.read("a"),
            lambda: files.upload(__file__, f"{fake.root}/b"),
            lambda: files.download(f"{fake.root}/b", tmp_path / "b"),
            lambda: sb.exec.run("echo hi"),
            lambda: sb.exec.run("cat", stdin=b"hi"),
        ):
            await call()
            assert open_streams == []

        async with sb.exec.terminal() as term:
            for _ in range(70):  # More than the terminal holds while nobody reads.
                await term.write("x")
            await asyncio.sleep(0.05)
            assert open_streams == ["open_terminal"]
        assert open_streams == []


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


@pytest.mark.parametrize("aborts_short_writes", [False, True])
async def test_slow_reader_gets_all_input(fake: FakeBackend, aborts_short_writes: bool) -> None:
    fake.aborts_short_writes = aborts_short_writes
    data = os.urandom(3 << 20)
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        result = await sb.exec.run("sleep 0.3; shasum -a 256 || sha256sum", stdin=data)
        assert result.stdout.split()[0] == hashlib.sha256(data).hexdigest()

        job = await sb.exec.start("sleep 0.3; wc -c")
        # Two calls at once must not mix.
        assert await asyncio.gather(
            job.send_input(data), job.send_input(b"x" * 100_000, close=True)
        ) == [len(data), len(data) + 100_000]
        assert int((await job.wait()).stdout) == len(data) + 100_000


@pytest.mark.parametrize("ends_during_send", [False, True])
async def test_command_may_end_without_reading_all_input(
    fake: FakeBackend, ends_during_send: bool
) -> None:
    fake.ends_during_send = ends_during_send
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        result = await sb.exec.run("head -1", stdin=b"line\n" * 400_000)
        assert (result.exit_code, result.stdout) == (0, "line\n")
        result = await sb.exec.run("echo done; exit 3", stdin=b"x" * 2_000_000)
        assert (result.exit_code, result.stdout) == (3, "done\n")


@pytest.mark.parametrize("hidden", [False, True])
async def test_upload_works_when_the_workspace_loses_data(
    fake: FakeBackend, tmp_path: Path, hidden: bool
) -> None:
    (tmp_path / "big").write_bytes(os.urandom(2_000_000))
    fake.write_cap, fake.hides_writes = (None, True) if hidden else (1_000_000, False)
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        await sb.files.upload(tmp_path, f"{fake.root}/up")
        assert (fake.root / "up/big").read_bytes() == (tmp_path / "big").read_bytes()
        assert await sb.files.list() == []

        # An upload that ends early there is an error.
        with pytest.raises(zeish.ZeishError, match=r"(?s)upload failed .*(null|Not a dir)"):
            await sb.files.upload(tmp_path, "/dev/null/x")


async def test_large_upload_is_sent_in_pieces(
    fake: FakeBackend, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("zeish._files.UPLOAD_WRITE_BYTES", 1 << 20)
    (tmp_path / "big").write_bytes(os.urandom((5 << 20) + 7))
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        await sb.files.upload(tmp_path / "big", f"{fake.root}/big")
        assert (fake.root / "big").read_bytes() == (tmp_path / "big").read_bytes()
        # No archive is left behind.
        assert await sb.files.list() == []


async def test_cancelled_call_ends_as_cancelled(
    fake: FakeBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def hang(*_: object, **__: object) -> None:
        # Like connectrpc's client.
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError as err:
            raise ConnectError(Code.CANCELED, "Request was cancelled") from err

    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        monkeypatch.setattr(FakeExec, "start", hang)
        monkeypatch.setattr(FakeData, "write_file_stream", hang)
        for call in (sb.exec.start("true"), sb.files.write("a", b"a")):
            # Python 3.10 has its own class for this; later versions use the builtin.
            with pytest.raises(asyncio.TimeoutError):
                await asyncio.wait_for(call, 0.05)


async def test_input_fails_when_nothing_reads_it(
    fake: FakeBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("zeish._exec.STDIN_STALL", 0.2)
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        job = await sb.exec.start("sleep 30")
        with pytest.raises(zeish.UnavailableError, match=r"stopped reading .* of 3145728 bytes"):
            await job.send_input(b"x" * (3 << 20))
        await job.kill()


async def test_upload_of_many_small_files_is_complete(fake: FakeBackend, tmp_path: Path) -> None:
    src, back = tmp_path / "src", tmp_path / "back"
    src.mkdir()
    for n in range(400):
        (src / f"{n:04}.txt").write_bytes(b"%d" % n * 500)
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        await sb.files.upload(src, f"{fake.root}/many")
        await sb.files.download(f"{fake.root}/many", back)
    assert {p.name: p.read_bytes() for p in back.iterdir()} == {
        p.name: p.read_bytes() for p in src.iterdir()
    }


async def test_failed_upload_says_why(fake: FakeBackend, tmp_path: Path) -> None:
    (tmp_path / "big").write_bytes(os.urandom(3 << 20))
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        with pytest.raises(zeish.ZeishError, match=r"(?s)upload failed .*(null|Not a dir)"):
            await sb.files.upload(tmp_path, "/dev/null/x")
        # Not sent a second time, since the archive arrived.
        assert fake.faults.calls["exec.start"] == 0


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


async def test_create_is_retried_with_one_idempotency_key(fake: FakeBackend) -> None:
    fake.faults.inject("create_sandbox", "unavailable")
    async with _client(fake) as z:
        await z.sandboxes.create(template="t")
        assert fake.faults.calls["create_sandbox"] == 2
        assert len(fake.sandboxes) == 1


async def test_windows_becomes_ready_and_refuses_what_needs_linux(
    fake: FakeBackend,
) -> None:
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="windows")
        assert (sb.info.status, sb.info.guest_os) == ("running", "windows")
        assert (await sb.exec.run("exit 3")).exit_code == 3
        await sb.files.write("a.txt", b"a")

        ran = fake.faults.calls["exec.run"], fake.faults.calls["exec.start"]
        refused = "only available on Linux sandboxes"
        with pytest.raises(zeish.NotSupportedError, match=refused):
            await sb.exec.run("whoami", user="app")
        assert ran == (fake.faults.calls["exec.run"], fake.faults.calls["exec.start"])
        async with sb.exec.terminal() as term:
            await term.write("exit")
            assert [chunk async for chunk in term] == []
        sent = [req for name, req in fake.cloud_calls if name == "open_terminal"][0].open
        assert (list(sent.argv), sent.shell) == ([], "")


async def test_windows_transfers_any_path(
    fake: FakeBackend, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("zeish._files.UPLOAD_WRITE_BYTES", 1 << 20)
    src, back = tmp_path / "src", tmp_path / "back"
    names = ("with space.txt", "grüße 日本語.txt", "sub/deeper/blob.bin", "sub/empty.txt")
    contents = dict(zip(names, (b"a", b"b", os.urandom(3 * (1 << 20) + 7), b""), strict=True))
    for name, data in contents.items():
        (src / name).parent.mkdir(parents=True, exist_ok=True)
        (src / name).write_bytes(data)
    (src / "empty folder").mkdir()

    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="windows")
        await sb.files.upload(src, "app")
        # The whole workspace, where the archive is while tar runs.
        await sb.files.download(".", back)
        got = {
            # macOS tar splits accented letters.
            unicodedata.normalize("NFC", str(p.relative_to(back / "app"))): p.read_bytes()
            for p in (back / "app").rglob("*")
            if p.is_file()
        }
        assert got == contents
        assert (back / "app/empty folder").is_dir()
        assert [p.name for p in back.iterdir()] == ["app"]

        await sb.files.upload(src / "sub/deeper/blob.bin", "one.bin")
        await sb.files.download("one.bin", tmp_path / "new/one.bin")
        assert (tmp_path / "new/one.bin").read_bytes() == contents["sub/deeper/blob.bin"]
        with pytest.raises(FileNotFoundError):
            await sb.files.download("missing", tmp_path / "missing")

        # Outside the workspace, into folders that do not exist yet.
        far = f"{fake.root}/new/deep"
        await sb.files.upload(src, far)
        await sb.files.download(far, tmp_path / "far")
        assert (tmp_path / "far/sub/deeper/blob.bin").read_bytes() == (
            contents["sub/deeper/blob.bin"]
        )
        await sb.files.upload(src / "with space.txt", f"{fake.root}/new/one file.txt")
        await sb.files.download(f"{fake.root}/new/one file.txt", tmp_path / "one")
        assert (tmp_path / "one").read_bytes() == b"a"
        # tar on this computer has no drives, so only the command counts here.
        with contextlib.suppress(zeish.ZeishError):
            await sb.files.upload(src, "C:\\zeish-no-drive\\x")
        assert list(fake.executions.values())[-1].spec.env["ZEISH_ROOT"] == "C:/"

        (src / "bad").write_bytes(b"x")
        await sb.files.write("app/bad/file", b"in the way")
        with pytest.raises(zeish.ZeishError, match="upload failed"):
            await sb.files.upload(src, "app")
        with pytest.raises(zeish.ZeishError, match="upload failed"):
            await sb.files.upload(src, "one.bin")
        assert await sb.files.read("one.bin") == contents["sub/deeper/blob.bin"]
        # No archive is left behind, also after a failure.
        assert sorted(f.name for f in await sb.files.list()) == ["app", "one.bin"]


async def test_ephemeral_and_ttl_are_sent_to_the_server(fake: FakeBackend) -> None:
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t", ephemeral=True)
        assert sb.info.labels["zeish.dev/ttl-seconds"] == "3600"
        with pytest.raises(ValueError, match="ephemeral"):
            await z.sandboxes.create(template="t", ttl=60)
        with pytest.raises(ValueError, match="86400"):
            await z.sandboxes.create(template="t", ephemeral=True, ttl=86401)


async def test_create_from_snapshot(fake: FakeBackend) -> None:
    async with _client(fake) as z:
        base = await z.sandboxes.create(template="t")
        await base.files.write("state.txt", b"kept")
        snap = await base.snapshot("base")
        copy = await z.sandboxes.create(source=zeish.SnapshotSource(snap.id))
        assert await copy.files.read("state.txt") == b"kept"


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
        fake.faults.inject("create_sandbox", "resource_exhausted", times=4)  # every attempt
        with pytest.raises(zeish.RateLimitedError):
            await z.sandboxes.create_many(3, template="t")
        live = [s for s in fake.sandboxes.values() if s.status == 3]
        assert len(live) == 4  # the two that succeeded in the failed group were destroyed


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


async def test_ready_wait_gives_the_reason_of_a_refused_start(fake: FakeBackend) -> None:
    fake.ready_after = 10_000
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t", wait=False)
        record = fake.sandboxes[sb.id]
        record.status = zeish.sandbox.control.v1.control_pb2.SANDBOX_STATE_STOPPED
        record.last_error = "insufficient memory"
        with pytest.raises(zeish.InvalidRequestError, match="stopped: insufficient memory"):
            await sb.wait_ready()


@pytest.mark.parametrize("target", ["refresh", "grant", "guest"])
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
            monkeypatch.setattr(sb._access, "unary", hang)

        with pytest.raises(zeish.ReadyTimeoutError):
            await asyncio.wait_for(sb.wait_ready(timeout=0.3), timeout=2)
        assert entered.is_set()


async def test_ready_wait_uses_the_answer_of_a_server_that_waits(
    fake: FakeBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake.waits_for_start = True
    fake.ready_after = 10_000
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        assert sb.info.status == "running"
        assert fake.faults.calls["get_sandbox_access"] == 1
        assert fake.faults.calls["get_sandbox"] == 0
        # No command of ours runs before the user's first one.
        assert not fake.executions
        assert (await sb.exec.run("echo hi")).stdout == "hi\n"
        assert fake.faults.calls["get_sandbox_access"] == 1


async def test_ready_wait_probes_steadily_with_one_grant(
    fake: FakeBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    forced: list[bool] = []
    probes: list[float] = []

    async def unary(*args, **kwargs):
        probes.append(asyncio.get_running_loop().time())
        if len(probes) < 6:
            # A proxy closes the connection while the access grant is on its way.
            raise zeish.ZeishError("") if len(probes) == 1 else zeish.UnavailableError("no route")

    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t", wait=False)
        await sb.refresh()
        real_grant = sb._access.grant

        async def grant(*, force: bool = False, desktop: bool = False):
            forced.append(force)
            return await real_grant(force=force, desktop=desktop)

        monkeypatch.setattr(sb._access, "grant", grant)
        monkeypatch.setattr(sb._access, "unary", unary)
        await sb.wait_ready()
    assert forced == [True] + [False] * 5
    # A wait that doubled would reach 3.2 s here.
    assert max(b - a for a, b in zip(probes, probes[1:], strict=False)) < 1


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
        "x-zeish-client": f"python/{zeish.__version__}",
    }
    assert zeish.ClientOptions.resolve(api_key="explicit").auth_headers()["x-api-key"] == "explicit"
    with pytest.raises(ValueError, match="either api_key= or bearer_token="):
        zeish.ClientOptions.resolve(api_key="explicit", bearer_token="explicit")


async def test_observability_and_access_methods(fake: FakeBackend) -> None:
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        assert (await sb.terminal_url()).startswith("https://term.fake/")
        preview = await sb.preview_code(3000, path="/x")
        assert preview.url.endswith(".fake/x") and preview.code == "code-1"
        await sb.share_port(3000, "public")
        assert [e.message for e in await sb.logs(service="app")] == ["up"]
        assert [e.type for e in await sb.events()] == ["state"]
        killed = await sb.kill()
        assert killed.id == sb.id
