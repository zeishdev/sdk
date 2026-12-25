"""Client configuration and credential resolution.

Explicit API keys or bearer tokens take precedence. With neither argument,
check ``ZEISH_API_KEY``, then ``~/.config/zeish.env`` (``ZEISH_API_KEY=`` or
``API_KEY=``), then ``ZEISH_ACCESS_TOKEN``. The API URL comes from the argument,
then ``ZEISH_API_URL``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from zeish import _spec
from zeish._version import VERSION

DEFAULT_API_URL = _spec.API_URL


@dataclass(frozen=True)
class RetryPolicy:
    """Exponential backoff with full jitter for unary calls."""

    attempts: int = _spec.RETRY_ATTEMPTS
    initial_backoff: float = _spec.RETRY_INITIAL_BACKOFF
    max_backoff: float = _spec.RETRY_MAX_BACKOFF


@dataclass(frozen=True)
class ClientOptions:
    api_url: str = DEFAULT_API_URL
    api_key: str | None = None
    # A session bearer (zeishctl login) instead of an API key.
    bearer_token: str | None = None
    # PEM CA bundle for a data plane served with a private certificate (dev fleets).
    sandbox_rpc_ca: bytes | None = None
    # How long create()/get(wait=True)/clone() wait for a sandbox to become usable.
    ready_timeout: float = _spec.READY_TIMEOUT
    # Per-RPC deadline for unary control-plane calls.
    request_timeout: float = _spec.REQUEST_TIMEOUT
    retry: RetryPolicy = field(default_factory=RetryPolicy)

    @classmethod
    def resolve(
        cls,
        *,
        api_key: str | None = None,
        bearer_token: str | None = None,
        api_url: str | None = None,
        **overrides: object,
    ) -> ClientOptions:
        if api_key and bearer_token:
            raise ValueError("Pass either api_key= or bearer_token=, not both")
        if not api_key and not bearer_token:
            api_key = os.environ.get(_spec.ENV_API_KEY) or _env_file_key()
            if not api_key:
                bearer_token = os.environ.get(_spec.ENV_ACCESS_TOKEN)
        if not api_key and not bearer_token:
            raise ValueError(
                "No Zeish credentials: pass api_key= or bearer_token=, set "
                "ZEISH_API_KEY, or add ZEISH_API_KEY=... to ~/.config/zeish.env"
            )
        ca = overrides.pop("sandbox_rpc_ca", None)
        ca_path = os.environ.get(_spec.ENV_SANDBOX_RPC_CA)
        if ca is None and ca_path:
            ca = Path(ca_path).read_bytes()
        url = (api_url or os.environ.get(_spec.ENV_API_URL) or DEFAULT_API_URL).rstrip("/")
        return cls(
            api_url=url,
            api_key=api_key,
            bearer_token=bearer_token,
            sandbox_rpc_ca=ca,  # type: ignore[arg-type]
            **overrides,  # type: ignore[arg-type]
        )

    def auth_headers(self) -> dict[str, str]:
        client = f"python/{VERSION}"
        if self.api_key:
            return {"x-api-key": self.api_key, "x-zeish-client": client}
        return {"authorization": f"Bearer {self.bearer_token}", "x-zeish-client": client}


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
