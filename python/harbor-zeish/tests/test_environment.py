from pathlib import Path
from types import SimpleNamespace

import pytest
from harbor.models.task.config import EnvironmentConfig, NetworkMode, NetworkPolicy, TaskOS
from harbor.models.trial.paths import TrialPaths
from harbor_zeish import environment as provider
from harbor_zeish.environment import ZeishEnvironment

from zeish import ExecResult as SDKExecResult


def make_environment(tmp_path: Path, **kwargs) -> ZeishEnvironment:
    return ZeishEnvironment(
        environment_dir=tmp_path,
        environment_name="tiny-task",
        session_id="tiny-task__trial__env",
        trial_paths=TrialPaths(tmp_path),
        task_env_config=kwargs.pop("task_env_config", EnvironmentConfig()),
        **kwargs,
    )


def test_maps_harbor_network_policies(tmp_path: Path) -> None:
    assert (
        ZeishEnvironment._to_internet_policy(NetworkPolicy(network_mode=NetworkMode.PUBLIC)) is None
    )
    assert (
        ZeishEnvironment._to_internet_policy(
            NetworkPolicy(network_mode=NetworkMode.NO_NETWORK)
        ).mode
        == "allow-list"
    )
    assert ZeishEnvironment._to_internet_policy(
        NetworkPolicy(network_mode=NetworkMode.ALLOWLIST, allowed_hosts=["pypi.org"])
    ).destinations == ("pypi.org",)


@pytest.mark.parametrize("host", ["*.example.com", "192.0.2.1", "example.com/24"])
def test_rejects_allowlist_entries_zeish_cannot_enforce(tmp_path: Path, host: str) -> None:
    with pytest.raises(ValueError):
        make_environment(
            tmp_path,
            network_policy=NetworkPolicy(network_mode=NetworkMode.ALLOWLIST, allowed_hosts=[host]),
        )


def test_requires_existing_template_until_image_publish_lands(tmp_path: Path) -> None:
    environment = make_environment(
        tmp_path,
        task_env_config=EnvironmentConfig(docker_image="python:3.12"),
    )

    with pytest.raises(ValueError, match="P1-3"):
        environment._template_id()


@pytest.mark.asyncio
async def test_start_maps_config_and_stop_deletes_sandbox(tmp_path: Path, monkeypatch) -> None:
    calls: dict[str, object] = {}

    class FakeSandbox:
        class exec:
            @staticmethod
            async def run(argv, **kwargs):
                calls["initialize"] = (argv, kwargs)
                return SimpleNamespace(ok=True)

        async def destroy(self) -> None:
            calls["destroyed"] = True

    class FakeSandboxes:
        async def create(self, **kwargs):
            calls["create"] = kwargs
            return FakeSandbox()

    class FakeClient:
        def __init__(self):
            self.sandboxes = FakeSandboxes()

        async def aclose(self):
            calls["closed"] = True

    monkeypatch.setattr(provider, "AsyncZeish", FakeClient)
    environment = make_environment(
        tmp_path,
        template="tmpl_dev",
        region="local",
        ttl=600,
        network_policy=NetworkPolicy(network_mode=NetworkMode.PUBLIC),
    )

    await environment.start()
    create = calls["create"]
    assert isinstance(create, dict)
    assert create["template"] == "tmpl_dev"
    assert create["region"] == "local"
    assert create["ephemeral"] is True
    assert create["ttl"] == 600
    assert create["internet"] is None
    assert calls["initialize"] == (
        ["install", "-d", "-m", "0777", "--", "/logs/agent", "/logs/user-agent",
         "/logs/verifier", "/logs/artifacts"],
        {"cwd": "/", "user": "root"},
    )

    await environment.stop()
    assert calls["destroyed"] is True
    assert calls["closed"] is True


@pytest.mark.asyncio
async def test_exec_preserves_harbor_user_and_phase_environment(tmp_path: Path) -> None:
    calls: dict[str, object] = {}

    class FakeExec:
        async def run(self, command, **kwargs):
            calls["command"] = command
            calls.update(kwargs)
            return SDKExecResult(exit_code=0, state="exited", stdout_bytes=b"ok")

    class FakeSandbox:
        exec = FakeExec()

    environment = make_environment(
        tmp_path,
        task_env_config=EnvironmentConfig(env={"TASK_VALUE": "task"}),
    )
    environment._sandbox = FakeSandbox()

    with environment.with_default_user(1000), environment.scoped_exec_env({"PHASE_VALUE": "agent"}):
        result = await environment.exec("id", env={"CALL_VALUE": "call"})

    assert result.return_code == 0
    assert calls["user"] == 1000
    assert calls["env"] == {
        "TASK_VALUE": "task",
        "CALL_VALUE": "call",
        "PHASE_VALUE": "agent",
    }


@pytest.mark.asyncio
async def test_windows_tasks_get_their_log_folders_and_no_linux_user(
    tmp_path: Path, monkeypatch
) -> None:
    calls: list[tuple[object, dict[str, object]]] = []

    class FakeSandbox:
        class exec:
            @staticmethod
            async def run(command, **kwargs):
                calls.append((command, kwargs))
                return SDKExecResult(exit_code=0, state="exited")

    class FakeSandboxes:
        async def create(self, **kwargs):
            return FakeSandbox()

    monkeypatch.setattr(
        provider, "AsyncZeish", lambda: SimpleNamespace(sandboxes=FakeSandboxes())
    )
    environment = make_environment(
        tmp_path, template="tmpl_win", task_env_config=EnvironmentConfig(os=TaskOS.WINDOWS)
    )

    await environment.start()
    await environment.exec("ver", user="root")

    command, kwargs = calls[0]
    # One command for each folder, so a folder that is there does not hide the next one.
    one = r'(if not exist "C:\logs\verifier\" mkdir "C:\logs\verifier")'
    assert one in command.split(" & ") and "install" not in command
    empty = environment._empty_dirs_command([r"C:\a", r"C:\b"])
    assert empty.count("(") == empty.count(")") and ") & (if exist" in empty
    assert kwargs == {}
    assert calls[1][0] == "ver" and calls[1][1]["user"] is None


@pytest.mark.parametrize(
    ("sdk_result", "return_code"),
    [
        (SDKExecResult(exit_code=0, state="signaled", signal=9), 137),
        (SDKExecResult(exit_code=0, state="signaled"), 128),
        (SDKExecResult(exit_code=0, state="timed_out"), 124),
        (SDKExecResult(exit_code=0, state="failed_to_start"), 1),
        (SDKExecResult(exit_code=0, state="unknown"), 1),
        (SDKExecResult(exit_code=7, state="exited"), 7),
    ],
)
@pytest.mark.asyncio
async def test_exec_reports_unsuccessful_terminal_states(
    tmp_path: Path, sdk_result: SDKExecResult, return_code: int
) -> None:
    class FakeExec:
        async def run(self, command, **kwargs):
            return sdk_result

    class FakeSandbox:
        exec = FakeExec()

    environment = make_environment(tmp_path)
    environment._sandbox = FakeSandbox()
    assert (await environment.exec("command")).return_code == return_code


@pytest.mark.asyncio
async def test_stop_without_delete_keeps_live_sandbox(tmp_path: Path, monkeypatch) -> None:
    calls: dict[str, object] = {}

    class FakeSandbox:
        class exec:
            @staticmethod
            async def run(argv, **kwargs):
                calls["initialize"] = (argv, kwargs)
                return SimpleNamespace(ok=True)

        async def destroy(self) -> None:
            calls["destroyed"] = True

    class FakeSandboxes:
        async def create(self, **kwargs):
            return FakeSandbox()

    class FakeClient:
        def __init__(self):
            self.sandboxes = FakeSandboxes()

        async def aclose(self):
            calls["closed"] = True

    monkeypatch.setattr(provider, "AsyncZeish", FakeClient)
    environment = make_environment(tmp_path, template="tmpl_dev")

    await environment.start()
    await environment.stop(delete=False)

    assert environment._sandbox is not None
    assert environment._client is not None
    assert "destroyed" not in calls
    assert "closed" not in calls
