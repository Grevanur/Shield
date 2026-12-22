"""Local SQLite metadata journal. Raw request and response fields have no columns."""

import json
import os
import sqlite3
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..policy import Action, Destination

_TABLE = """
CREATE TABLE IF NOT EXISTS audit_events (
    request_id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    policy_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    entity_types TEXT NOT NULL,
    entity_counts TEXT NOT NULL,
    action TEXT NOT NULL,
    reason_codes TEXT NOT NULL,
    detection_ms REAL NOT NULL,
    destination TEXT NOT NULL,
    provider_invoked INTEGER CHECK (provider_invoked IN (0, 1)),
    provider_status TEXT NOT NULL
);
"""


@dataclass(frozen=True, slots=True)
class AuditEvent:
    request_id: str
    policy_id: str
    policy_version: str
    entity_counts: dict[str, int]
    action: Action
    reason_codes: tuple[str, ...]
    detection_ms: float
    destination: Destination


class AuditStore:
    def __init__(self, path: Path, retention_days: int) -> None:
        self._path = path
        self._retention = timedelta(days=retention_days)

    def initialize(self) -> None:
        self._path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        descriptor = os.open(self._path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            mode = os.fstat(descriptor).st_mode
            if not stat.S_ISREG(mode) or mode & 0o077:
                raise ValueError("Audit store must be a private regular file")
        finally:
            os.close(descriptor)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(_TABLE)
            columns = connection.execute("PRAGMA table_info(audit_events)").fetchall()
            if any(column[1] == "provider_invoked" and column[3] for column in columns):
                connection.execute("ALTER TABLE audit_events RENAME TO audit_events_legacy")
                connection.execute(_TABLE)
                connection.execute(
                    """INSERT INTO audit_events
                       SELECT request_id, timestamp, policy_id, policy_version, entity_types,
                              entity_counts, action, reason_codes, detection_ms, destination,
                              CASE WHEN provider_status = 'pending' THEN NULL
                                   ELSE provider_invoked END, provider_status
                       FROM audit_events_legacy""",
                )
                connection.execute("DROP TABLE audit_events_legacy")
            connection.execute(
                "CREATE INDEX IF NOT EXISTS audit_event_timestamp ON audit_events(timestamp)",
            )
            self._prune(connection, self._now())

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        uri = f"{self._path.absolute().as_uri()}?mode=rw"
        connection = sqlite3.connect(uri, uri=True, timeout=1.0)
        try:
            with connection:
                connection.execute("PRAGMA secure_delete = ON")
                yield connection
        finally:
            connection.close()

    def ready(self) -> bool:
        with self._connect() as connection:
            connection.execute("SELECT request_id FROM audit_events LIMIT 1").fetchone()
        return True

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    def _prune(self, connection: sqlite3.Connection, now: datetime) -> None:
        connection.execute(
            "DELETE FROM audit_events WHERE timestamp < ?", ((now - self._retention).isoformat(),),
        )

    def record(self, event: AuditEvent, *, provider_pending: bool = False) -> None:
        now = self._now()
        with self._connect() as connection:
            self._prune(connection, now)
            connection.execute(
                "INSERT INTO audit_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    event.request_id, now.isoformat(), event.policy_id, event.policy_version,
                    json.dumps(sorted(event.entity_counts)),
                    json.dumps(event.entity_counts, sort_keys=True),
                    event.action, json.dumps(event.reason_codes), round(event.detection_ms, 3),
                    event.destination, None if provider_pending else 0,
                    "pending" if provider_pending else "not_invoked",
                ),
            )

    def finish_provider(self, event: AuditEvent, status: str, reason: str | None = None) -> None:
        reason_codes = (*event.reason_codes, reason) if reason else event.reason_codes
        with self._connect() as connection:
            cursor = connection.execute(
                """UPDATE audit_events
                   SET provider_invoked = 1, provider_status = ?, reason_codes = ?
                   WHERE request_id = ? AND provider_status = 'pending'""",
                (status, json.dumps(reason_codes), event.request_id),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Pending audit event unavailable")
