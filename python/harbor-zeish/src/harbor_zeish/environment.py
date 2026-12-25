"""Thin Harbor adapter. Protocol, auth, retries, and transfers stay in ``zeish``."""

from __future__ import annotations

import os
from pathlib import Path, PureWindowsPath

from harbor.environments.base import BaseEnvironment, ExecResult
from harbor.environments.capabilities import EnvironmentCapabilities
from harbor.environments.options import EnvironmentOptions
from harbor.models.task.config import NetworkMode, NetworkPolicy, TaskOS
from harbor.models.trial.paths import EnvironmentPaths
from pydantic import Field

from zeish import AsyncSandbox, AsyncZeish, InternetPolicy


class ZeishEnvironmentOptions(EnvironmentOptions):
    """User options accepted by ``harbor run -e harbor_zeish:ZeishEnvironment``."""

    template: str | None = Field(
        default=None,
        description="Existing Zeish template ID. Defaults to ZEISH_TEMPLATE.",
    )
    region: str | None = Field(default=None, description="Zeish region for this sandbox.")
    ttl: int = Field(
        default=3600, gt=0, le=86400, description="Requested ephemeral sandbox TTL in seconds."
    )


class ZeishEnvironment(BaseEnvironment):
    """Run each Harbor trial in an ephemeral Zeish sandbox.

    ``docker_image`` requires P1-3's image-to-template API. Until that is
    available, configure ``template`` or ``ZEISH_TEMPLATE`` with an existing
    Zeish template ID.
    """

    options_model = ZeishEnvironmentOptions
    _client: AsyncZeish | None = None
    _sandbox: AsyncSandbox | None = None

    @staticmethod
    def type() -> str:
        return "harbor_zeish"

    @property
    def capabilities(self) -> EnvironmentCapabilities:
        # The template decides which system runs, and Harbor asks before there is one.
        return EnvironmentCapabilities(windows=True)

    def _validate_definition(self) -> None:
        # Harbor accepts a prebuilt image without an environment directory.
        # Zeish currently needs a template ID; image publishing is P1-3.
        if self.task_env_config.docker_image:
            return
        if not self.environment_dir.exists():
            raise FileNotFoundError(
                f"Harbor environment directory not found: {self.environment_dir}"
            )

    def _template_id(self) -> str:
        assert isinstance(self.options, ZeishEnvironmentOptions)
        template = self.options.template or os.environ.get("ZEISH_TEMPLATE")
        if not template:
            image = self.task_env_config.docker_image
            if image:
                raise ValueError(
                    "Harbor docker_image needs Zeish P1-3 image publishing. "
                    "Set environment.kwargs.template to an existing Zeish template ID."
                )
            raise ValueError(
                "Set environment.kwargs.template or ZEISH_TEMPLATE to an existing "
                "Zeish template ID."
            )
        return template

    def _internet_policy(self) -> InternetPolicy | None:
        policy = self.network_policy
        if policy.network_mode == NetworkMode.PUBLIC:
            # Harbor's public mode inherits the template/org policy.
            return None
        if policy.network_mode == NetworkMode.NO_NETWORK:
            return InternetPolicy.deny_all()
        if policy.network_mode == NetworkMode.ALLOWLIST:
            # The Zeish egress proxy currently accepts exact DNS names only.
            hosts = list(policy.allowed_hosts)
            unsupported = [
                host for host in hosts if host.startswith("*.") or "/" in host or ":" in host
            ]
            if unsupported:
                raise ValueError(
                    "Zeish allowlists currently support exact hostnames only; "
                    f"unsupported entries: {', '.join(unsupported)}"
                )
            return InternetPolicy.allow_only(hosts)
        raise ValueError(f"Unsupported Harbor network mode: {policy.network_mode}")

    async def start(self, force_build: bool = False) -> None:
        if self._sandbox is not None:
            return
        if force_build:
            raise ValueError(
                "Zeish does not build Harbor Dockerfiles; use an existing template ID."
            )
        if self._internet_policy() is not None:
            raise ValueError(
                "Zeish cannot enforce Harbor's restricted network policy atomically at sandbox "
                "creation yet; use a public policy or a template with the required egress policy."
            )
        client = AsyncZeish()
        try:
            cpu = self.task_env_config.cpus
            memory_mb = self.task_env_config.memory_mb
            if cpu is not None and int(cpu) != cpu:
                raise ValueError("Zeish sandbox CPU must be a whole number")
            self._sandbox = await client.sandboxes.create(
                template=self._template_id(),
                name=self.session_id,
                region=self.options.region
                if isinstance(self.options, ZeishEnvironmentOptions)
                else None,
                cpu=int(cpu) if cpu is not None else None,
                memory_mb=memory_mb,
                labels={
                    "harbor.environment": self.environment_name,
                    "harbor.session": self.session_id,
                },
                internet=self._internet_policy(),
                ephemeral=True,
                ttl=self.options.ttl if isinstance(self.options, ZeishEnvironmentOptions) else 3600,
                wait=True,
            )
            self._client = client
            paths = EnvironmentPaths.for_os(self.os)
            log_dirs = [str(path) for path in (
                paths.agent_dir, paths.user_agent_dir, paths.verifier_dir, paths.artifacts_dir
            )]
            if self.os == TaskOS.WINDOWS:
                result = await self._sandbox.exec.run(self._ensure_dirs_command(log_dirs))
            else:
                result = await self._sandbox.exec.run(
                    ["install", "-d", "-m", "0777", "--", *log_dirs], cwd="/", user="root"
                )
            if not result.ok:
                raise RuntimeError(f"Could not initialize Harbor log directories: {result.stderr}")
        except BaseException:
            if self._client is None:
                await client.aclose()
            else:
                await self.stop()
            raise

    # Harbor joins its commands for Windows with ``&``. cmd.exe counts all that follows an
    # ``if`` as part of it, so one folder that is there already would end the whole line.
    def _ensure_dirs_command(self, dirs, *, chmod: bool = True) -> str:
        if self.os != TaskOS.WINDOWS:
            return super()._ensure_dirs_command(dirs, chmod=chmod)
        return " & ".join(
            rf'(if not exist "{path}\" mkdir "{path}")' for path in map(PureWindowsPath, dirs)
        )

    def _empty_dirs_command(self, dirs, *, chmod: bool = True) -> str:
        if self.os != TaskOS.WINDOWS:
            return super()._empty_dirs_command(dirs, chmod=chmod)
        return " & ".join(
            rf'(if exist "{path}\" (del /f /q "{path}\*" 2>nul '
            rf'& for /d %I in ("{path}\*") do rmdir /s /q "%I") '
            rf'else (del /f /q "{path}" 2>nul & mkdir "{path}"))'
            for path in map(PureWindowsPath, dirs)
        )

    async def stop(self, delete: bool = True) -> None:
        client, sandbox = self._client, self._sandbox
        if not delete:
            # The control API has no suspend operation. Keep the live client and
            # sandbox available until a later start()/stop(delete=True).
            return
        self._client = None
        self._sandbox = None
        if client is None:
            return
        try:
            if sandbox is not None and delete:
                await sandbox.destroy()
        finally:
            await client.aclose()

    async def exec(
        self,
        command: str,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
        timeout_sec: int | None = None,
        user: str | int | None = None,
    ) -> ExecResult:
        sandbox = self._require_sandbox()
        result = await sandbox.exec.run(
            command,
            cwd=cwd or self.task_env_config.workdir or None,
            env=self._merge_env(env),
            timeout=timeout_sec,
            # Commands on Windows have one user, and the SDK switches users with Linux tools.
            user=None if self.os == TaskOS.WINDOWS else self._resolve_user(user),
        )
        # The protocol defines exit_code only for normal exits.
        if result.state == "exited":
            exit_code = result.exit_code
        elif result.state == "timed_out":
            exit_code = 124
        elif result.state == "signaled":
            exit_code = 128 + max(result.signal, 0)
        else:
            exit_code = result.exit_code or 1
        return ExecResult(stdout=result.stdout, stderr=result.stderr, return_code=exit_code)

    async def upload_file(self, source_path: Path | str, target_path: str) -> None:
        await self._require_sandbox().files.upload(source_path, target_path)

    async def upload_dir(self, source_dir: Path | str, target_dir: str) -> None:
        await self._require_sandbox().files.upload(source_dir, target_dir)

    async def download_file(self, source_path: str, target_path: Path | str) -> None:
        await self._require_sandbox().files.download(source_path, target_path)

    async def download_dir(self, source_dir: str, target_dir: Path | str) -> None:
        await self._require_sandbox().files.download(source_dir, target_dir)

    async def _apply_network_policy(self, network_policy: NetworkPolicy) -> None:
        await self._require_sandbox().set_internet_policy(self._to_internet_policy(network_policy))

    @staticmethod
    def _to_internet_policy(policy: NetworkPolicy) -> InternetPolicy | None:
        if policy.network_mode == NetworkMode.PUBLIC:
            return None
        if policy.network_mode == NetworkMode.NO_NETWORK:
            return InternetPolicy.deny_all()
        if policy.network_mode == NetworkMode.ALLOWLIST:
            hosts = list(policy.allowed_hosts)
            unsupported = [
                host for host in hosts if host.startswith("*.") or "/" in host or ":" in host
            ]
            if unsupported:
                raise ValueError(
                    "Zeish allowlists currently support exact hostnames only; "
                    f"unsupported entries: {', '.join(unsupported)}"
                )
            return InternetPolicy.allow_only(hosts)
        raise ValueError(f"Unsupported Harbor network mode: {policy.network_mode}")

    def _require_sandbox(self) -> AsyncSandbox:
        if self._sandbox is None:
            raise RuntimeError("Zeish sandbox is not running; call start() first")
        return self._sandbox
