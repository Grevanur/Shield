"""Trusted server configuration."""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from ..policy import Destination

_TOKEN = re.compile(r"[A-Za-z0-9._~+/=-]{16,256}")


@dataclass(frozen=True, slots=True)
class Settings:
    token: str | None = field(default=None, repr=False)
    allow_unauthenticated: bool = False
    policy_directory: Path = Path("policies")
    policy_id: str = "us-financial-services"
    destination: Destination = Destination.EXTERNAL_LLM
    audit_path: Path = Path(".pdp-shield/audit.sqlite3")
    retention_days: int = 30
    max_body_bytes: int = 32_768
    body_timeout_seconds: float = 5.0
    provider_timeout_seconds: float = 5.0

    def __post_init__(self) -> None:
        if self.token is None and not self.allow_unauthenticated:
            raise ValueError("Configure a bearer token or explicitly enable unauthenticated mode")
        if self.token is not None and not _TOKEN.fullmatch(self.token):
            raise ValueError("Invalid gateway bearer token format")
        if not 1 <= self.retention_days <= 365 or not 1024 <= self.max_body_bytes <= 65_536:
            raise ValueError("Invalid gateway retention or byte limit")
        if not 0 < self.body_timeout_seconds <= 60 or not 0 < self.provider_timeout_seconds <= 60:
            raise ValueError("Invalid gateway timeout")
        if not isinstance(self.destination, Destination):
            raise ValueError("Invalid configured destination")

    @classmethod
    def from_env(cls) -> "Settings":
        unauthenticated = os.getenv("PDP_SHIELD_ALLOW_UNAUTHENTICATED", "false")
        if unauthenticated not in {"true", "false"}:
            raise ValueError("Invalid unauthenticated mode setting")
        try:
            destination = Destination(os.getenv("PDP_SHIELD_DESTINATION", "external_llm"))
            retention = int(os.getenv("PDP_SHIELD_AUDIT_RETENTION_DAYS", "30"))
            max_bytes = int(os.getenv("PDP_SHIELD_MAX_BODY_BYTES", "32768"))
            body_timeout = float(os.getenv("PDP_SHIELD_BODY_TIMEOUT_SECONDS", "5"))
            provider_timeout = float(os.getenv("PDP_SHIELD_PROVIDER_TIMEOUT_SECONDS", "5"))
        except ValueError:
            raise ValueError("Invalid gateway destination or numeric setting") from None
        return cls(
            token=os.getenv("PDP_SHIELD_TOKEN"),
            allow_unauthenticated=unauthenticated == "true",
            policy_directory=Path(os.getenv("PDP_SHIELD_POLICY_DIRECTORY", "policies")),
            policy_id=os.getenv("PDP_SHIELD_POLICY_ID", "us-financial-services"),
            destination=destination,
            audit_path=Path(os.getenv("PDP_SHIELD_AUDIT_PATH", ".pdp-shield/audit.sqlite3")),
            retention_days=retention,
            max_body_bytes=max_bytes,
            body_timeout_seconds=body_timeout,
            provider_timeout_seconds=provider_timeout,
        )
