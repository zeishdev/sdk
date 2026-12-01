"""Unit tests for core paths the conformance scenarios exercise only indirectly."""

from __future__ import annotations

import json

import pytest
from fake_backend import FakeBackend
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


async def test_large_download_falls_back_to_detached_exec(fake: FakeBackend, tmp_path) -> None:
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        src = tmp_path / "blob"
        src.write_bytes(b"x" * 300_000)
        await sb.files.upload(src, f"{fake.root}/blob")
        await sb.files.download(f"{fake.root}/blob", tmp_path / "back")
        assert (tmp_path / "back").read_bytes() == src.read_bytes()
        assert fake.faults.calls["exec.start"] >= 1


async def test_exec_run_sends_stdin_through_send_input(fake: FakeBackend) -> None:
    async with _client(fake) as z:
        sb = await z.sandboxes.create(template="t")
        result = await sb.exec.run("cat", stdin=b"small input")
        assert result.stdout == "small input"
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
