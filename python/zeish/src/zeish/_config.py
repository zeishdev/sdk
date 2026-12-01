"""Client configuration and credential resolution.

Resolution order matches zeishctl so one credential works for both:
explicit argument → ``ZEISH_API_KEY`` env → ``~/.config/zeish.env`` (``ZEISH_API_KEY=`` or
``API_KEY=`` line). The API URL comes from the argument, then ``ZEISH_API_URL``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_API_URL = "https://api.zei.sh"


@dataclass(frozen=True)
class RetryPolicy:
    """Exponential backoff with full jitter for unary calls."""

    attempts: int = 4
    initial_backoff: float = 0.2
    max_backoff: float = 5.0


@dataclass(frozen=True)
class ClientOptions:
    api_url: str = DEFAULT_API_URL
    api_key: str | None = None
    # A session bearer (zeishctl login) instead of an API key.
    bearer_token: str | None = None
    # PEM CA bundle for a data plane served with a private certificate (dev fleets).
    sandbox_rpc_ca: bytes | None = None
    # How long create()/get(wait=True)/clone() wait for a sandbox to become usable.
    ready_timeout: float = 300.0
    # Per-RPC deadline for unary control-plane calls.
    request_timeout: float = 60.0
    retry: RetryPolicy = field(default_factory=RetryPolicy)

    @classmethod
    def resolve(
        cls,
        *,
        api_key: str | None = None,
        api_url: str | None = None,
        **overrides: object,
    ) -> ClientOptions:
        key = api_key or os.environ.get("ZEISH_API_KEY") or _env_file_key()
        bearer = overrides.pop("bearer_token", None) or os.environ.get("ZEISH_ACCESS_TOKEN")
        if not key and not bearer:
            raise ValueError(
                "No Zeish credentials: pass api_key=, set ZEISH_API_KEY, "
                "or add ZEISH_API_KEY=... to ~/.config/zeish.env"
            )
        ca = overrides.pop("sandbox_rpc_ca", None)
        ca_path = os.environ.get("ZEISH_SANDBOX_RPC_CA")
        if ca is None and ca_path:
            ca = Path(ca_path).read_bytes()
        url = (api_url or os.environ.get("ZEISH_API_URL") or DEFAULT_API_URL).rstrip("/")
        return cls(
            api_url=url,
            api_key=key,
            bearer_token=bearer,  # type: ignore[arg-type]
            sandbox_rpc_ca=ca,  # type: ignore[arg-type]
            **overrides,  # type: ignore[arg-type]
        )

    def auth_headers(self) -> dict[str, str]:
        if self.api_key:
            return {"x-api-key": self.api_key, "x-zeish-client": "python"}
        return {"authorization": f"Bearer {self.bearer_token}", "x-zeish-client": "python"}


def _env_file_key() -> str | None:
    for path in (Path.home() / ".config" / "zeish.env",):
        try:
            text = path.read_text()
        except OSError:
            continue
        for raw in text.splitlines():
            line = raw.strip()
            for prefix in ("ZEISH_API_KEY=", "API_KEY="):
                if line.startswith(prefix):
                    value = line[len(prefix) :].strip().strip("\"'")
                    if value:
                        return value
    return None
